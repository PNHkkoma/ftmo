import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Print immutable challenger evaluation metadata"
    )
    parser.add_argument("--model-id", required=True)
    args = parser.parse_args()
    path = Path("models/challengers") / args.model_id / "metadata.json"
    metadata = json.loads(path.read_text(encoding="utf-8"))
    if not metadata.get("metrics"):
        raise SystemExit("evaluation metrics missing")
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()
