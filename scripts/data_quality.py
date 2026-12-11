import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.ml.dataset import dataset_hash, load_bars


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate one canonical MT5 bar CSV")
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    frame = load_bars(args.csv)
    gaps = frame.time.diff().dropna().value_counts().head(5)
    print(
        json.dumps(
            {
                "path": str(args.csv),
                "rows": len(frame),
                "start": frame.time.iloc[0].isoformat(),
                "end": frame.time.iloc[-1].isoformat(),
                "sha256": dataset_hash(args.csv),
                "most_common_intervals": {
                    str(key): int(value) for key, value in gaps.items()
                },
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
