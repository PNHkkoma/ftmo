import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.db.session import SessionLocal
from app.domain.schemas import Bar, BarBatch
from app.ml.dataset import load_bars
from app.services.market_data import ingest_bars


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--symbol", default="EURUSD")
    p.add_argument("--timeframe", required=True, choices=["M15", "H1", "H4"])
    p.add_argument("--file", type=Path, required=True)
    a = p.parse_args()
    frame = load_bars(a.file)
    bars = [Bar(**row) for row in frame.to_dict("records")]
    with SessionLocal() as db:
        print(
            {
                "inserted": ingest_bars(
                    db,
                    BarBatch(
                        symbol=a.symbol,
                        timeframe=a.timeframe,
                        bars=bars,
                        source="MT5_CSV",
                    ),
                )
            }
        )


if __name__ == "__main__":
    main()
