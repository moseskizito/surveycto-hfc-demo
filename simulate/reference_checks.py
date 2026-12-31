"""Reference implementation of the R checks, in pandas.

It applies the same rules as R/*.R, with the same thresholds (config/thresholds.csv), and writes the results
to data/expected/. After running the R code, compare_output.py checks that R produced the same flags.
Run from the repository root:  python simulate/reference_checks.py
"""
import math
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
EXPECTED = ROOT / "data" / "expected"


def thresholds():
    cfg = pd.read_csv(ROOT / "config" / "thresholds.csv")
    return dict(zip(cfg.name, cfg.value.astype(float)))


def load():
    s = pd.read_csv(RAW / "vht_household_survey_WIDE.csv", keep_default_na=True)
    s.columns = [c.lower() for c in s.columns]
    s["submitted"] = s["submissiondate"].map(lambda x: datetime.strptime(x, "%b %d, %Y %I:%M:%S %p"))
    s["text_audit"] = s["text_audit"].fillna("")
    pre = pd.read_csv(ROOT / "form" / "hh_preload.csv")
    bc = pd.read_csv(RAW / "vht_backcheck_WIDE.csv")
    bc.columns = [c.lower() for c in bc.columns]
    bc = bc.rename(columns={c: f"bc_{c}" for c in ("hhsize", "roof", "n_nets", "vht_visit", "key")})
    return s, pre, bc


def run(s, pre, bc, t):
    out = {}
    comp = s[s.visit_outcome == 1].copy()

    d = s[s.hhid.duplicated(keep=False)].sort_values(["hhid", "submitted"])
    out["duplicates"] = d[["key", "hhid", "enum_id", "submissiondate", "visit_outcome"]]

    out["not_in_sample"] = s[~s.hhid.isin(pre.hhid)][["key", "hhid", "enum_id"]].sort_values("hhid")

    c = comp.assign(duration_min=comp.duration / 60)
    c["flag"] = np.where(c.duration_min < t["min_minutes"], "too short",
                         np.where(c.duration_min > t["max_minutes"], "too long", ""))
    out["durations"] = c[c.flag != ""][["key", "hhid", "enum_id", "duration_min", "flag"]].sort_values(["enum_id", "hhid"])

    e = c.groupby("enum_id").agg(completes=("duration", "count"), mean_minutes=("duration_min", "mean")).reset_index()
    med = e.mean_minutes.median()
    e["flag"] = np.where(e.mean_minutes < t["enum_speed_ratio"] * med, "much faster than other enumerators", "")
    out["enumerators"] = e

    rows = []
    for v in ["hhsize", "n_nets", "resp_age"]:
        x = comp[v]
        m, sd = x.mean(), x.std(ddof=1)
        f = comp[x.notna() & ((x - m).abs() > t["outlier_sd"] * sd)]
        rows.append(f[["key", "hhid", "enum_id", v]].rename(columns={v: "value"}).assign(variable=v))
    out["outliers"] = pd.concat(rows).sort_values(["variable", "hhid"])

    ages = comp[[f"member_age_{i}" for i in range(1, 23)]]
    rels = comp[[f"member_rel_{i}" for i in range(1, 23)]]
    cc = comp.assign(u5_roster=ages.isin([0, 1, 2, 3, 4]).sum(axis=1), n_heads=(rels == 1).sum(axis=1))
    rules = {
        "nets_slept_gt_hhsize": (cc.nets_slept > cc.hhsize) & cc.nets_slept.notna() & cc.hhsize.notna(),
        "u5_count_differs_from_roster": (cc.n_children_u5 != cc.u5_roster) & cc.n_children_u5.notna(),
        "not_exactly_one_head": cc.n_heads != 1,
    }
    out["consistency"] = pd.concat(cc[r][["key", "hhid", "enum_id"]].assign(check=name)
                                   for name, r in rules.items()).sort_values(["check", "hhid"])

    g = comp.merge(pre[["hhid", "vill_lat", "vill_lon"]], on="hhid", how="inner")
    rad = math.pi / 180
    a = (np.sin((g["gps-latitude"] - g.vill_lat) * rad / 2) ** 2 +
         np.cos(g.vill_lat * rad) * np.cos(g["gps-latitude"] * rad) * np.sin((g["gps-longitude"] - g.vill_lon) * rad / 2) ** 2)
    g["km"] = 2 * 6371 * np.arcsin(np.sqrt(a))
    out["gps"] = g[g.km > t["gps_max_km"]][["key", "hhid", "enum_id", "km"]].sort_values("hhid")

    ta = []
    for _, r in comp[comp.text_audit != ""].iterrows():
        f = pd.read_csv(RAW / r.text_audit.replace("\\", "/"))
        secs = f.loc[f["Field name"] == "consent", "Total duration (seconds)"]
        ta.append((r.key, r.hhid, r.enum_id, float(secs.mean()) if len(secs) else np.nan))
    ta = pd.DataFrame(ta, columns=["key", "hhid", "enum_id", "consent_seconds"])
    out["textaudit"] = ta[ta.consent_seconds < t["consent_min_seconds"]].sort_values(["enum_id", "hhid"])

    first = comp.sort_values(["hhid", "submitted"]).drop_duplicates("hhid")
    m = first[["hhid", "enum_id", "hhsize", "roof", "n_nets", "vht_visit"]].merge(bc, on="hhid", how="inner")
    long = pd.concat(pd.DataFrame({"hhid": m.hhid, "enum_id": m.enum_id, "variable": v,
                                   "different": (m[v] != m[f"bc_{v}"]).astype(int)})
                     for v in ["hhsize", "roof", "n_nets", "vht_visit"])
    by_enum = long.groupby(["enum_id", "variable"]).different.agg(compared="count", different="sum").reset_index()
    overall = long.groupby("variable").different.agg(compared="count", different="sum").reset_index().assign(enum_id=0)
    b = pd.concat([overall, by_enum])
    b["rate"] = b.different / b.compared
    out["backcheck"] = b[["enum_id", "variable", "compared", "different", "rate"]].sort_values(["enum_id", "variable"])

    o = s.assign(visits=1, complete=(s.visit_outcome == 1).astype(int), partial=(s.visit_outcome == 2).astype(int),
                 refused=(s.visit_outcome == 3).astype(int), noncontact=s.visit_outcome.isin([4, 5]).astype(int),
                 ineligible=s.visit_outcome.isin([6, 7]).astype(int))
    cols = ["visits", "complete", "partial", "refused", "noncontact", "ineligible"]
    rates = pd.concat([o.groupby("enum_id")[cols].sum().reset_index(),
                       pd.DataFrame([o[cols].sum()]).assign(enum_id=0)])
    elig = rates.complete + rates.partial + rates.refused + rates.noncontact
    rates["response_rate"] = rates.complete / elig
    rates["refusal_rate"] = rates.refused / elig
    rates["contact_rate"] = (rates.complete + rates.partial + rates.refused) / elig
    out["outcome_rates"] = rates[["enum_id"] + cols + ["response_rate", "refusal_rate", "contact_rate"]].sort_values("enum_id")

    hh = s.assign(complete=(s.visit_outcome == 1).astype(int)).groupby("hhid").complete.max().reset_index()
    p = pre[["hhid", "village"]].merge(hh, on="hhid", how="left")
    p["visited"] = p.complete.notna().astype(int)
    p["complete"] = p.complete.fillna(0).astype(int)
    pr = p.groupby("village").agg(sample=("hhid", "count"), visited=("visited", "sum"), complete=("complete", "sum")).reset_index()
    pr["pending"] = pr["sample"] - pr.visited
    pr["pct_complete"] = 100 * pr.complete / pr["sample"]
    out["progress"] = pr
    return out


def main():
    s, pre, bc = load()
    results = run(s, pre, bc, thresholds())
    EXPECTED.mkdir(parents=True, exist_ok=True)
    for name, df in results.items():
        df.to_csv(EXPECTED / f"{name}.csv", index=False, lineterminator="\n")
        print(f"{name:14s} {len(df):4d} rows")


if __name__ == "__main__":
    main()
