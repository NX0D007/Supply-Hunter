import argparse
from pathlib import Path

from .apply_events import append_review_event
from .schemas import ReviewEvent


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate and append one reviewer event to a review batch log."
    )
    parser.add_argument("--batch", type=Path, required=True)
    parser.add_argument("--events", type=Path, required=True)
    parser.add_argument("--event", type=Path, required=True)
    args = parser.parse_args()
    event = ReviewEvent.model_validate_json(args.event.read_text(encoding="utf-8"))
    append_review_event(args.batch, args.events, event)
    print(f"Appended event {event.event_id} for example {event.example_id}")


if __name__ == "__main__":
    main()
