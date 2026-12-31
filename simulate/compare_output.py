"""Compare the R results in output/checks/ with the reference results in data/expected/.

Run after  Rscript R/00_run_all.R :   python simulate/compare_output.py
Exits with status 1 if any check differs.
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUTPUT, EXPECTED = ROOT / "output" / "checks", ROOT / "data" / "expected"

# checks that list flagged interviews: compare the set of (key, label) pairs
ROW_CHECKS = {"duplicates": [], "not_in_sample": [], "durations": ["flag"], "outliers": ["variable"],
              "consistency": ["check"], "gps": [], "textaudit": []}
# summary tables: compare numbers row by row
TABLES = {"enumerators": ["enum_id"], "backcheck": ["enum_id", "variable"], "outcome_rates": ["enum_id"],
          "progress": ["village"]}


def read(path):
    df = pd.read_csv(path)
    if "note" in df.columns:                     # R writes a 'no issues found' row for empty checks
        return df.iloc[0:0].drop(columns="note")
    return df


def main():
    failures = 0
    for name, labels in ROW_CHECKS.items():
        s, e = read(OUTPUT / f"{name}.csv"), read(EXPECTED / f"{name}.csv")
        cols = ["key"] + labels
        got = set(map(tuple, s[cols].fillna("").astype(str).values)) if len(s) else set()
        want = set(map(tuple, e[cols].fillna("").astype(str).values))
        ok = got == want
        failures += not ok
        print(f"{'OK  ' if ok else 'DIFF'} {name:14s} R {len(got):3d}  expected {len(want):3d}"
              + ("" if ok else f"  missing {sorted(want - got)[:3]}  extra {sorted(got - want)[:3]}"))
    for name, keys in TABLES.items():
        s, e = read(OUTPUT / f"{name}.csv"), read(EXPECTED / f"{name}.csv")
        m = e.merge(s, on=keys, how="outer", suffixes=("_exp", "_r"), indicator=True)
        bad = [] if (m._merge == "both").all() else ["rows differ"]
        for col in [c for c in e.columns if c not in keys]:
            a, b = m[f"{col}_exp"], m[f"{col}_r"]
            if pd.api.types.is_numeric_dtype(a) and pd.api.types.is_numeric_dtype(b):
                if not ((a - b).abs() <= 1e-4 * (1 + a.abs())).all():
                    bad.append(col)
            elif not (a.fillna("").astype(str) == b.fillna("").astype(str)).all():
                bad.append(col)
        failures += bool(bad)
        print(f"{'OK  ' if not bad else 'DIFF'} {name:14s} {len(e)} rows" + ("" if not bad else f"  differ: {bad}"))
    print("\nR matches the reference results." if not failures else f"\n{failures} check(s) differ.")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
