import argparse
import json

import numpy as np
import pandas as pd


def main():
    p = argparse.ArgumentParser()
    p.add_argument("csv")
    p.add_argument("--runs", type=int, default=10000)
    p.add_argument("--seed", type=int, default=42)
    a = p.parse_args()
    values = pd.read_csv(a.csv)["net_r"].to_numpy()
    rng = np.random.default_rng(a.seed)
    d = []
    for _ in range(a.runs):
        equity = np.cumsum(rng.choice(values, len(values), replace=True) * 0.20)
        d.append(float(np.max(np.maximum.accumulate(equity) - equity)))
    print(
        json.dumps(
            {
                "median_max_dd_pct": np.percentile(d, 50),
                "p90": np.percentile(d, 90),
                "p95": np.percentile(d, 95),
                "p99": np.percentile(d, 99),
                "probability_over_3pct": np.mean(np.array(d) > 3),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
