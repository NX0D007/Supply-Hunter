import argparse
import json
from pathlib import Path

from evaluation.reviewed_v2.schemas import load_records


def create_split_template(batch_path: Path, output_path: Path) -> Path:
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite split template: {output_path}")
    records = load_records(batch_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("x", encoding="utf-8", newline="\n") as file:
        file.write(
            json.dumps(
                {record.id: "development" for record in records},
                ensure_ascii=False,
                indent=2,
            )
            + "\n"
        )
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create a split map template; every example starts in development."
    )
    parser.add_argument("--batch", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = create_split_template(args.batch, args.output)
    print(f"Split map template written to {output}; assign held_out/challenge before review.")


if __name__ == "__main__":
    main()
