from collections import Counter
from itertools import combinations
import unicodedata
from typing import Any

from app.services.knowledge_base import KnowledgeBaseService
from app.services.optimization_service import (
    optimize_with_knowledge_base,
    optimize_with_retriever,
)
from app.services.retrieval import ProductRetriever
from evaluation.v2.metrics import calculate_ranking_metrics

from .schemas import ReviewRecord


_REQUIRED_HELD_OUT_FIELDS = {
    "product_identity",
    "category",
    "term_relevance",
}


def _term_key(value: str) -> str:
    return unicodedata.normalize("NFC", value).casefold().strip()


def evaluate_reviewed_records(
    records: list[ReviewRecord],
    knowledge_base: KnowledgeBaseService,
    k: int = 5,
) -> dict[str, Any]:
    if k < 1:
        raise ValueError("k must be at least 1")
    statuses = Counter(record.review_status for record in records)
    held_out = [
        record
        for record in records
        if record.review_status == "adjudicated"
        and record.evaluation_split == "held_out"
    ]
    adjudicated_development = [
        record
        for record in records
        if record.review_status == "adjudicated"
        and record.evaluation_split == "development"
    ]
    agreement_records = [
        record for record in records if len(record.reviewer_judgments) >= 2
    ]
    incomplete: list[str] = []
    for record in held_out:
        if len(record.reviewer_judgments) < 2:
            incomplete.append(record.id)
            continue
        if any(
            not _REQUIRED_HELD_OUT_FIELDS.issubset(judgment.reviewed_fields)
            for judgment in record.reviewer_judgments
        ):
            incomplete.append(record.id)

    if incomplete:
        raise ValueError(
            "Held-out adjudicated records have incomplete independent judgments: "
            + ", ".join(sorted(incomplete))
        )
    if not held_out:
        return {
            "status": "not_ready",
            "held_out_adjudicated_count": 0,
            "development_adjudicated_count": len(adjudicated_development),
            "excluded_counts": {
                "pending": statuses.get("pending", 0),
                "in_review": statuses.get("in_review", 0),
                "reviewed": statuses.get("reviewed", 0),
                "disputed": statuses.get("disputed", 0),
                "adjudicated_development": len(adjudicated_development),
                "adjudicated_without_held_out_split": sum(
                    record.review_status == "adjudicated"
                    and record.evaluation_split != "held_out"
                    for record in records
                ),
            },
            "inter_reviewer_agreement": _agreement_report(agreement_records),
            "legacy_exact": None,
            "candidate": None,
        }

    candidate_retriever = ProductRetriever(knowledge_base)
    legacy = _evaluate_variant(held_out, knowledge_base, None, candidate_retriever, k)
    candidate = _evaluate_variant(
        held_out,
        knowledge_base,
        candidate_retriever,
        candidate_retriever,
        k,
    )
    return {
        "status": "evaluated",
        "held_out_adjudicated_count": len(held_out),
        "development_adjudicated_count": len(adjudicated_development),
        "excluded_counts": {
            "pending": statuses.get("pending", 0),
            "in_review": statuses.get("in_review", 0),
            "reviewed": statuses.get("reviewed", 0),
            "disputed": statuses.get("disputed", 0),
            "adjudicated_development": len(adjudicated_development),
            "adjudicated_without_held_out_split": sum(
                record.review_status == "adjudicated"
                and record.evaluation_split != "held_out"
                for record in records
            ),
        },
        "inter_reviewer_agreement": _agreement_report(agreement_records),
        "legacy_exact": legacy,
        "candidate": candidate,
    }


def _evaluate_variant(
    records: list[ReviewRecord],
    knowledge_base: KnowledgeBaseService,
    retriever: ProductRetriever | None,
    diagnostics_retriever: ProductRetriever,
    k: int,
) -> dict[str, Any]:
    examples: list[dict[str, Any]] = []
    term_cases: list[tuple[list[str], list[str]]] = []
    for record in records:
        judgment = record.adjudicated_judgment
        if judgment is None:
            raise ValueError(f"Record {record.id} is missing adjudication")
        if retriever is None:
            response = optimize_with_knowledge_base(
                record.product_description,
                record.language,
                knowledge_base,
            )
            match = knowledge_base.find_product(response.normalized_product)
        else:
            response = optimize_with_retriever(
                record.product_description,
                record.language,
                retriever,
            )
            match = retriever.retrieve(
                record.product_description,
                record.language,
            ).product
        diagnostic = diagnostics_retriever.retrieve(
            record.product_description,
            record.language,
        )
        predictions = [suggestion.term for suggestion in response.suggestions]
        relevant_terms = [
            item.term
            for item in judgment.term_judgments
            if item.language == record.language and item.relevance == "relevant"
        ]
        term_cases.append((relevant_terms, predictions))
        examples.append(
            {
                "id": record.id,
                "product_description": record.product_description,
                "language": record.language,
                "expected_product_id": judgment.expected_product_id,
                "should_abstain": judgment.should_abstain,
                "expected_category": judgment.expected_category,
                "challenge_tags": record.challenge_tags,
                "matched_product_id": match.product_id if match else None,
                "detected_category": response.detected_category,
                "expected_relevant_terms": relevant_terms,
                "predicted_terms": predictions,
                "retrieval_decision": diagnostic.decision_reason,
                "retrieval_match_type": (
                    diagnostic.candidate.match_type if diagnostic.candidate else None
                ),
                "retrieval_score": (
                    diagnostic.candidate.score if diagnostic.candidate else None
                ),
            }
        )

    expected_matches = [row for row in examples if not row["should_abstain"]]
    abstentions = [row for row in examples if row["should_abstain"]]
    correct_matches = sum(
        row["matched_product_id"] == row["expected_product_id"]
        for row in expected_matches
    )
    correct_abstentions = sum(row["matched_product_id"] is None for row in abstentions)
    accepted_matches = sum(row["matched_product_id"] is not None for row in examples)
    category_examples = [
        row for row in examples if row["expected_category"] is not None
    ]
    correct_categories = sum(
        row["detected_category"] == row["expected_category"]
        for row in category_examples
    )
    per_language: dict[str, Any] = {}
    for language in sorted({record.language for record in records}):
        language_rows = [row for row in examples if row["language"] == language]
        language_expected = [row for row in language_rows if not row["should_abstain"]]
        language_abstentions = [row for row in language_rows if row["should_abstain"]]
        language_correct = sum(
            row["matched_product_id"] == row["expected_product_id"]
            for row in language_expected
        )
        language_accepted = sum(
            row["matched_product_id"] is not None for row in language_rows
        )
        language_false_accepts = sum(
            row["matched_product_id"] is not None for row in language_abstentions
        )
        language_category_rows = [
            row for row in language_rows if row["expected_category"] is not None
        ]
        language_category_correct = sum(
            row["detected_category"] == row["expected_category"]
            for row in language_category_rows
        )
        per_language[language] = {
            "example_count": len(language_rows),
            "correct_expected_product_matches": language_correct,
            "expected_product_match_count": len(language_expected),
            "expected_product_coverage": (
                language_correct / len(language_expected) if language_expected else None
            ),
            "abstention_false_accepts": language_false_accepts,
            "expected_abstentions": len(language_abstentions),
            "abstention_false_accept_rate": (
                language_false_accepts / len(language_abstentions)
                if language_abstentions
                else None
            ),
            "accepted_match_precision": (
                language_correct / language_accepted if language_accepted else None
            ),
            "category_accuracy": (
                language_category_correct / len(language_category_rows)
                if language_category_rows
                else None
            ),
            "term_ranking": calculate_ranking_metrics(
                [
                    (
                        row["expected_relevant_terms"],
                        row["predicted_terms"],
                    )
                    for row in language_rows
                ],
                k,
            ),
        }

    return {
        "example_count": len(examples),
        "term_ranking": calculate_ranking_metrics(term_cases, k),
        "product_decision_accuracy": {
            "correct_decisions": correct_matches + correct_abstentions,
            "adjudicated_examples": len(examples),
            "rate": (
                (correct_matches + correct_abstentions) / len(examples)
                if examples
                else None
            ),
        },
        "expected_product_match_coverage": {
            "correct_matches": correct_matches,
            "expected_match_examples": len(expected_matches),
            "rate": correct_matches / len(expected_matches) if expected_matches else None,
        },
        "accepted_match_precision": {
            "correct_matches": correct_matches,
            "accepted_matches": accepted_matches,
            "rate": correct_matches / accepted_matches if accepted_matches else None,
        },
        "abstention_false_accept_rate": {
            "false_accepts": len(abstentions) - correct_abstentions,
            "expected_abstentions": len(abstentions),
            "rate": (
                (len(abstentions) - correct_abstentions) / len(abstentions)
                if abstentions
                else None
            ),
        },
        "category_accuracy": {
            "correct_categories": correct_categories,
            "labeled_examples": len(category_examples),
            "rate": correct_categories / len(category_examples)
            if category_examples
            else None,
        },
        "by_language": per_language,
        "by_category": {
            category: _group_metrics(
                [
                    row
                    for row in examples
                    if (row["expected_category"] or "outside_seed_taxonomy")
                    == category
                ],
                k,
            )
            for category in sorted(
                {
                    row["expected_category"] or "outside_seed_taxonomy"
                    for row in examples
                }
            )
        },
        "by_challenge_tag": {
            tag: _group_metrics(
                [
                    row
                    for row in examples
                    if (
                        tag in row["challenge_tags"]
                        if tag != "untagged"
                        else not row["challenge_tags"]
                    )
                ],
                k,
            )
            for tag in sorted(
                {
                    tag
                    for row in examples
                    for tag in (row["challenge_tags"] or ["untagged"])
                }
            )
        },
        "examples": examples,
    }


def _group_metrics(rows: list[dict[str, Any]], k: int) -> dict[str, Any]:
    expected_matches = [row for row in rows if not row["should_abstain"]]
    abstentions = [row for row in rows if row["should_abstain"]]
    correct_matches = sum(
        row["matched_product_id"] == row["expected_product_id"]
        for row in expected_matches
    )
    correct_abstentions = sum(row["matched_product_id"] is None for row in abstentions)
    accepted_matches = sum(row["matched_product_id"] is not None for row in rows)
    category_rows = [row for row in rows if row["expected_category"] is not None]
    correct_categories = sum(
        row["detected_category"] == row["expected_category"] for row in category_rows
    )
    return {
        "example_count": len(rows),
        "term_ranking": calculate_ranking_metrics(
            [
                (row["expected_relevant_terms"], row["predicted_terms"])
                for row in rows
            ],
            k,
        ),
        "product_decision_accuracy": {
            "correct_decisions": correct_matches + correct_abstentions,
            "adjudicated_examples": len(rows),
            "rate": (
                (correct_matches + correct_abstentions) / len(rows) if rows else None
            ),
        },
        "expected_product_match_coverage": {
            "correct_matches": correct_matches,
            "expected_match_examples": len(expected_matches),
            "rate": correct_matches / len(expected_matches) if expected_matches else None,
        },
        "accepted_match_precision": {
            "correct_matches": correct_matches,
            "accepted_matches": accepted_matches,
            "rate": correct_matches / accepted_matches if accepted_matches else None,
        },
        "abstention_false_accept_rate": {
            "false_accepts": len(abstentions) - correct_abstentions,
            "expected_abstentions": len(abstentions),
            "rate": (
                (len(abstentions) - correct_abstentions) / len(abstentions)
                if abstentions
                else None
            ),
        },
        "category_accuracy": {
            "correct_categories": correct_categories,
            "labeled_examples": len(category_rows),
            "rate": (
                correct_categories / len(category_rows) if category_rows else None
            ),
        },
    }


def _agreement_report(records: list[ReviewRecord]) -> dict[str, Any]:
    identity_pairs: list[tuple[str, str]] = []
    category_pairs: list[tuple[str, str]] = []
    term_pairs: list[tuple[str, str]] = []
    pairwise_rows: list[dict[str, Any]] = []
    reviewer_pair_metrics: dict[tuple[str, str], dict[str, list[tuple[str, str]]]] = {}
    all_reviewer_ids: set[str] = set()
    for record in records:
        all_reviewer_ids.update(
            judgment.reviewer_id for judgment in record.reviewer_judgments
        )
        for first, second in combinations(record.reviewer_judgments, 2):
            left, right = (
                (first, second)
                if first.reviewer_id < second.reviewer_id
                else (second, first)
            )
            pair_key = tuple(sorted((left.reviewer_id, right.reviewer_id)))
            pair_metrics = reviewer_pair_metrics.setdefault(
                pair_key,
                {"identity": [], "category": [], "term_relevance": []},
            )
            left_identity = (
                "abstain"
                if left.should_abstain
                else f"product:{left.expected_product_id}"
            )
            right_identity = (
                "abstain"
                if right.should_abstain
                else f"product:{right.expected_product_id}"
            )
            identity_pairs.append((left_identity, right_identity))
            pair_metrics["identity"].append((left_identity, right_identity))
            category_pairs.append(
                (
                    left.expected_category or "null",
                    right.expected_category or "null",
                )
            )
            pair_metrics["category"].append(
                (
                    left.expected_category or "null",
                    right.expected_category or "null",
                )
            )

            left_terms = {
                (item.language, _term_key(item.term)): item.relevance
                for item in left.term_judgments
            }
            right_terms = {
                (item.language, _term_key(item.term)): item.relevance
                for item in right.term_judgments
            }
            shared = sorted(set(left_terms) & set(right_terms))
            shared_pairs = [(left_terms[key], right_terms[key]) for key in shared]
            term_pairs.extend(shared_pairs)
            pair_metrics["term_relevance"].extend(shared_pairs)
            pairwise_rows.append(
                {
                    "example_id": record.id,
                    "reviewer_a": left.reviewer_id,
                    "reviewer_b": right.reviewer_id,
                    "identity_agreement": left_identity == right_identity,
                    "category_agreement": left.expected_category
                    == right.expected_category,
                    "term_common_judgment_count": len(shared),
                    "term_agreement_count": sum(
                        left_terms[key] == right_terms[key] for key in shared
                    ),
                }
            )
    exactly_two_reviewers = len(all_reviewer_ids) == 2
    reviewer_pair_reports = {
        f"{left}__{right}": {
            "product_decision": _agreement_metrics(metrics["identity"]),
            "category": _agreement_metrics(metrics["category"]),
            "term_relevance": _agreement_metrics(metrics["term_relevance"]),
        }
        for (left, right), metrics in sorted(reviewer_pair_metrics.items())
    }
    return {
        "pairwise_comparison_count": len(pairwise_rows),
        "reviewer_count": len(all_reviewer_ids),
        "product_decision": _agreement_metrics(
            identity_pairs,
            include_kappa=exactly_two_reviewers,
        ),
        "category": _agreement_metrics(
            category_pairs,
            include_kappa=exactly_two_reviewers,
        ),
        "term_relevance": _agreement_metrics(
            term_pairs,
            include_kappa=exactly_two_reviewers,
        ),
        "by_reviewer_pair": reviewer_pair_reports,
        "pairwise_examples": pairwise_rows,
        "kappa_note": (
            "Aggregate Cohen's kappa is reported only when exactly two distinct "
            "reviewers contributed; pairwise kappa is also reported per reviewer "
            "pair. Kappa is null when its expected-chance denominator is zero."
        ),
    }


def _agreement_metrics(
    pairs: list[tuple[str, str]],
    include_kappa: bool = True,
) -> dict[str, Any]:
    if not pairs:
        return {
            "paired_judgment_count": 0,
            "observed_agreement": None,
            "cohens_kappa": None,
        }
    observed = sum(left == right for left, right in pairs) / len(pairs)
    left_counts = Counter(left for left, _ in pairs)
    right_counts = Counter(right for _, right in pairs)
    labels = set(left_counts) | set(right_counts)
    expected = sum(
        left_counts[label] * right_counts[label] for label in labels
    ) / (len(pairs) ** 2)
    kappa = (
        (observed - expected) / (1 - expected)
        if include_kappa and expected < 1
        else None
    )
    return {
        "paired_judgment_count": len(pairs),
        "observed_agreement": observed,
        "cohens_kappa": kappa,
    }
