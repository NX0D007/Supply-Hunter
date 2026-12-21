"""Retrieval v4 vs frozen v3 comparison (evaluation v6).

Run from ai_engine:
    .\\.venv\\Scripts\\python.exe -m evaluation.v6.compare

Compares v3 and v4 on (a) the 100-example benchmark against both the frozen v2
catalog snapshot and the live catalog, and (b) a fixed probe set of inputs that
failed during Chrome QA. Writes evaluation/v6/results/retrieval_v4_comparison.json.
Earlier reports (v2-v5) are not read or modified.
"""

import hashlib
import json
from pathlib import Path

from app.services.knowledge_base import DATA_DIRECTORY, KnowledgeBaseService
from app.services.retrieval import ProductRetriever
from app.services.retrieval_v4 import ProductRetrieverV4

EVALUATION_DIRECTORY = Path(__file__).resolve().parents[1]
DATASET = EVALUATION_DIRECTORY / "data" / "sourcing_examples.jsonl"
SNAPSHOT = EVALUATION_DIRECTORY / "fixtures" / "v2_catalog_snapshot"
OUTPUT = Path(__file__).resolve().parent / "results" / "retrieval_v4_comparison.json"

# Inputs observed failing in Chrome QA (docs/MANUAL_QA_CHROME.md) plus controls.
PROBES = [
    ("Pompe-Centrifuge!", "fr"),
    ("acide-citrique", "fr"),
    ("Printed-circuit BOARD", "en"),
    ("ble", "fr"),
    ("farine de ble", "fr"),
    ("organic wheat flour", "en"),
    ("coton carton", None),
    ("centrifugal pmup", "en"),
    ("canne à sucre", "fr"),
    ("laptop", None),
]


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _sha256_directory(path: Path) -> str:
    digest = hashlib.sha256()
    for file in sorted(path.glob("*.json")):
        digest.update(file.name.encode("utf-8"))
        digest.update(file.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


def _decision(result) -> dict:
    return {
        "status": result.decision_reason,
        "product_id": result.product.product_id if result.product else None,
    }


def compare_catalog(catalog: Path, rows: list[dict]) -> dict:
    knowledge_base = KnowledgeBaseService.from_directory(catalog)
    v3, v4 = ProductRetriever(knowledge_base), ProductRetrieverV4(knowledge_base)
    changed, correct_v3, correct_v4 = [], 0, 0
    for row in rows:
        before = _decision(v3.retrieve(row["product_description"], row["language"]))
        outcome = v4.retrieve_with_variant(row["product_description"], row["language"])
        after = _decision(outcome.result)
        correct_v3 += before["product_id"] == row["expected_product_id"]
        correct_v4 += after["product_id"] == row["expected_product_id"]
        if before != after:
            changed.append({"id": row["id"], "v3": before, "v4": after, "query_variant": outcome.query_variant})
    return {
        "catalog_sha256": _sha256_directory(catalog),
        "product_count": len(knowledge_base.products),
        "expected_product_matches": {"v3": correct_v3, "v4": correct_v4, "total": len(rows)},
        "changed_examples": changed,
    }


def build_report() -> dict:
    rows = [json.loads(line) for line in DATASET.read_text(encoding="utf-8").splitlines() if line.strip()]
    live = KnowledgeBaseService.from_directory(DATA_DIRECTORY)
    v3, v4 = ProductRetriever(live), ProductRetrieverV4(live)
    probes = []
    for query, language in PROBES:
        outcome = v4.retrieve_with_variant(query, language)
        probes.append({
            "query": query,
            "language": language,
            "v3": _decision(v3.retrieve(query, language)),
            "v4": _decision(outcome.result),
            "query_variant": outcome.query_variant,
            "subsumption_resolved": outcome.subsumption_resolved,
        })
    return {
        "evaluation": {
            "evaluation_version": "6",
            "purpose": "retrieval_v4_vs_v3_regression_and_probe_comparison",
            "dataset_sha256": _sha256_file(DATASET),
            "note": "Benchmark labels are not human-reviewed; this report shows behaviour changes, not real-world quality.",
        },
        "benchmark": {
            "v2_catalog_snapshot": compare_catalog(SNAPSHOT, rows),
            "live_catalog": compare_catalog(DATA_DIRECTORY, rows),
        },
        "probes": probes,
    }


def main() -> None:
    report = build_report()
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
