import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from app.services.knowledge_base import KnowledgeBaseService
from evaluation.reviewed_v2.schemas import load_events, load_records
from evaluation.reviewed_v2.workflow import apply_review_events

from .schemas import PacketExample, PacketMetadata, ProductCard, ReviewerPacket
from .integrity import json_directory_sha256, task_id_for


REVIEWED_V3_DIRECTORY = Path(__file__).resolve().parent
EVALUATION_DIRECTORY = REVIEWED_V3_DIRECTORY.parent
DEFAULT_CATALOG = EVALUATION_DIRECTORY / "fixtures" / "v2_catalog_snapshot"
DEFAULT_RUBRIC = REVIEWED_V3_DIRECTORY / "data" / "rubric.json"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _canonical_sha256(payload: dict[str, Any]) -> str:
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _packet_core(packet: dict[str, Any]) -> dict[str, Any]:
    core = json.loads(json.dumps(packet))
    core["metadata"].pop("packet_sha256", None)
    return core


def export_packet(
    batch_path: Path,
    manifest_path: Path,
    reviewer_id: str,
    output_path: Path,
    catalog_directory: Path = DEFAULT_CATALOG,
    rubric_path: Path = DEFAULT_RUBRIC,
    packet_mode: str = "first_pass",
    event_log_path: Path | None = None,
) -> Path:
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", reviewer_id):
        raise ValueError("reviewer_id must contain lowercase letters, digits, '_' or '-'.")
    if output_path.resolve().parent != batch_path.resolve().parent:
        raise ValueError("Reviewer packets must be stored beside the coordinator batch.")
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite reviewer packet: {output_path}")

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        rubric = json.loads(rubric_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError("Unable to read campaign manifest or review rubric.") from error
    if manifest.get("review_mode") != "blind_two_pass":
        raise ValueError("Reviewer packets require a blind_two_pass campaign.")
    if manifest.get("batch_sha256") != _sha256(batch_path):
        raise ValueError("Campaign batch hash does not match its manifest.")
    if manifest.get("catalog_sha256") != json_directory_sha256(catalog_directory):
        raise ValueError("Catalog snapshot hash does not match the campaign manifest.")
    if manifest.get("rubric_sha256") != _sha256(rubric_path):
        raise ValueError("Rubric hash does not match the campaign manifest.")
    if packet_mode not in {"first_pass", "adjudication"}:
        raise ValueError("packet_mode must be first_pass or adjudication.")
    records = load_records(batch_path)
    if any(record.review_mode != "blind_two_pass" for record in records):
        raise ValueError("Batch contains records outside blind_two_pass mode.")
    if packet_mode == "first_pass":
        if any(record.review_status != "pending" for record in records):
            raise ValueError("First-pass packets can only be exported from pending records.")
        selected_records = records
    else:
        if event_log_path is None:
            raise ValueError("Adjudication packets require the campaign event log.")
        events = load_events(event_log_path)
        if any(
            event.batch_id != manifest.get("batch_id")
            or event.batch_version != str(manifest.get("batch_version"))
            for event in events
        ):
            raise ValueError("Campaign event log contains events from another batch version.")
        records = apply_review_events(records, events)
        selected_records = [
            record
            for record in records
            if record.review_status in {"reviewed", "disputed"}
            and len(record.reviewer_judgments) >= 2
        ]
        if not selected_records:
            raise ValueError("No two-review records are ready for adjudication.")
    if any(record.evaluation_split is None for record in selected_records):
        raise ValueError("Every record must have a frozen evaluation split before export.")

    knowledge_base = KnowledgeBaseService.from_directory(catalog_directory)
    product_cards = [
        ProductCard(
            product_id=product.product_id,
            canonical_name=product.canonical_name,
            category=product.category,
            terminology={
                language: product.terminology[language]
                for language in ("en", "fr")
            },
            industry_terms={
                language: product.industry_terms.get(language, [])
                for language in ("en", "fr")
            },
            verification_status=product.verification_status,
            review_notes=product.review_notes,
            source_references=[
                reference.model_dump(mode="json")
                for reference in product.source_references
            ],
        )
        for product in knowledge_base.products
    ]

    packet_data: dict[str, Any] = {
        "metadata": {
            "packet_id": (
                f"{manifest['batch_id']}-{reviewer_id}"
                if packet_mode == "first_pass"
                else f"{manifest['batch_id']}-adjudication-{reviewer_id}"
            ),
            "packet_mode": packet_mode,
            "reviewer_id": reviewer_id,
            "batch_id": manifest["batch_id"],
            "batch_version": str(manifest["batch_version"]),
            "batch_sha256": manifest["batch_sha256"],
            "packet_sha256": "",
            "catalog_sha256": manifest["catalog_sha256"],
            "rubric_sha256": manifest["rubric_sha256"],
            "rubric_version": rubric["rubric_version"],
        },
        "rubric": rubric,
        "product_cards": [
            card.model_dump(mode="json") for card in product_cards
        ],
        "examples": [
            PacketExample(
                id=task_id_for(manifest["batch_id"], record.id),
                product_description=record.product_description,
                language=record.language,
                locale=record.locale,
                prior_judgments=(
                    [
                        judgment.model_dump(mode="json")
                        for judgment in record.reviewer_judgments
                    ]
                    if packet_mode == "adjudication"
                    else []
                ),
            ).model_dump(mode="json")
            for record in selected_records
        ],
    }
    packet_data["metadata"]["packet_sha256"] = _canonical_sha256(
        _packet_core(packet_data)
    )
    packet = ReviewerPacket.model_validate(packet_data)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    packet_manifest_path = output_path.parent / (
        f"{packet.metadata.packet_id}.packet-manifest.json"
    )
    existing = [path for path in (output_path, packet_manifest_path) if path.exists()]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite reviewer packet artifacts: "
            + ", ".join(str(path) for path in existing)
        )
    serialized = (
        json.dumps(
            packet.model_dump(mode="json"),
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    with output_path.open("x", encoding="utf-8", newline="\n") as file:
        file.write(serialized)
    packet_manifest = {
        "packet_id": packet.metadata.packet_id,
        "packet_mode": packet.metadata.packet_mode,
        "reviewer_id": packet.metadata.reviewer_id,
        "batch_id": packet.metadata.batch_id,
        "batch_version": packet.metadata.batch_version,
        "batch_sha256": packet.metadata.batch_sha256,
        "packet_sha256": packet.metadata.packet_sha256,
        "packet_file": output_path.name,
        "packet_file_sha256": hashlib.sha256(
            serialized.encode("utf-8")
        ).hexdigest(),
    }
    with packet_manifest_path.open("x", encoding="utf-8", newline="\n") as file:
        file.write(json.dumps(packet_manifest, indent=2) + "\n")
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export a blind, versioned reviewer packet."
    )
    parser.add_argument("--batch", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--reviewer-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    parser.add_argument("--rubric", type=Path, default=DEFAULT_RUBRIC)
    parser.add_argument(
        "--mode",
        choices=("first_pass", "adjudication"),
        default="first_pass",
    )
    parser.add_argument("--events", type=Path)
    args = parser.parse_args()
    output = export_packet(
        args.batch,
        args.manifest,
        args.reviewer_id,
        args.output,
        args.catalog,
        args.rubric,
        args.mode,
        args.events,
    )
    print(f"{args.mode} reviewer packet written to {output}")


if __name__ == "__main__":
    main()
