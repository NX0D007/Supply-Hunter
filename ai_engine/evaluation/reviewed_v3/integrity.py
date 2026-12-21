import hashlib
import json
from pathlib import Path
from typing import Any


def canonical_sha256(payload: dict[str, Any]) -> str:
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def packet_sha256(packet: dict[str, Any]) -> str:
    core = json.loads(json.dumps(packet))
    metadata = core.get("metadata")
    if not isinstance(metadata, dict):
        raise ValueError("Reviewer packet is missing metadata.")
    claimed_hash = metadata.pop("packet_sha256", None)
    if not isinstance(claimed_hash, str):
        raise ValueError("Reviewer packet is missing its content hash.")
    return canonical_sha256(core)


def json_directory_sha256(directory: Path) -> str:
    digest = hashlib.sha256()
    files = sorted(directory.glob("*.json"), key=lambda path: path.name)
    if not files:
        raise ValueError(f"No JSON files found to fingerprint in {directory}.")
    for path in files:
        digest.update(path.name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def task_id_for(batch_id: str, example_id: str) -> str:
    digest = hashlib.sha256(f"{batch_id}:{example_id}".encode("utf-8")).hexdigest()
    return f"task-{digest[:16]}"
