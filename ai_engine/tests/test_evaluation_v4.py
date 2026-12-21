from evaluation.v4.evaluate import evaluate_quality


def test_v4_report_reproduces_baselines_and_reports_strategy_counts() -> None:
    report = evaluate_quality()

    assert report["evaluation"]["evaluation_version"] == "4"
    assert report["baseline_parity"] == {
        "legacy_metrics_match_v2": True,
        "legacy_and_candidate_metrics_match_saved_v3": True,
    }
    assert report["review_queue"]["record_count"] == 100
    assert report["review_queue"]["reviewed_count"] == 0
    assert report["review_queue"]["status_counts"]["pending"] == 100
    assert report["human_reviewed_evaluation"]["status"] == "not_ready"
    assert report["human_reviewed_evaluation"]["metrics"] is None
    assert report["candidate"]["strategy_analysis"]["exact"]["count"] == 17
    assert report["candidate"]["strategy_analysis"]["phrase"]["count"] == 38
    assert report["candidate"]["strategy_analysis"]["token"]["count"] == 0
    assert report["candidate"]["strategy_analysis"]["fuzzy"]["count"] == 4
    assert report["candidate"]["strategy_analysis"]["rejected"]["count"] == 41
    assert report["candidate"]["strategy_analysis_by_language"]["fr"]["fuzzy"]["count"] == 3
    assert report["candidate"]["strategy_analysis_by_language"]["en"]["phrase"]["count"] == 17


def test_v4_false_positive_counts_are_marked_unverified() -> None:
    report = evaluate_quality()
    analysis = report["false_positive_analysis"]

    assert analysis["label_status"] == "manually_authored_unreviewed"
    assert analysis["verified_false_positive_count"] is None
    assert analysis["unknown_label_disagreements"]["count"] == 0
    assert analysis["unknown_label_disagreements"]["denominator"] == 40
    assert analysis["known_product_rejections"]["examples"][0]["id"] == "industrial-en-05"
    assert analysis["by_language"]["fr"]["unknown_label_disagreements"]["count"] == 0


def test_v4_report_contains_paired_outcomes_and_explainability() -> None:
    report = evaluate_quality()
    rows = report["candidate"]["per_example_diagnostics"]
    fuzzy = next(row for row in rows if row["match_type"] == "fuzzy")

    assert report["paired_product_match_outcomes"]["candidate_added_match"] == 42
    assert report["paired_product_match_outcomes"]["same_match"] == 17
    assert report["paired_product_match_outcomes"]["both_rejected"] == 41
    assert fuzzy["legacy_exact"]["matched_product_id"] is None
    assert fuzzy["diagnostics"]["decision_reason"] == "accepted"
    assert fuzzy["diagnostics"]["ranked_candidates"][0]["token_alignments"]
    assert fuzzy["term_suggestion_delta"]["added_terms"] == ["PCB"]
