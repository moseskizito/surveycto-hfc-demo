"""Simulate SurveyCTO exports for the demo survey, with known problems planted in them.

Writes (all simulated, seeded, reproducible):
  form/hh_preload.csv                         sample list used by pulldata() in the form
  data/raw/vht_household_survey_WIDE.csv      main survey export (SurveyCTO wide format)
  data/raw/media/TA_*.csv                     one text audit per interview (paradata)
  data/raw/vht_backcheck_WIDE.csv             back-check re-interviews of ~10% of completed households
  data/planted_issues.csv                     every problem planted on purpose, for checking the checks

Run from the repository root:  python simulate/simulate.py
"""
import csv
import math
import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261101

VILLAGES = {  # name: (lat, lon) - real Mukono sub-county names, simulated centroids
    "Kasawo": (0.5260, 32.8370), "Nakifuma": (0.5580, 32.7860), "Ntenjeru": (0.2370, 32.7840),
    "Seeta": (0.3600, 32.7090), "Goma": (0.3800, 32.6900), "Nama": (0.4300, 32.6600),
    "Kyampisi": (0.3700, 32.8200), "Nabbaale": (0.3450, 32.8650), "Ngogwe": (0.2900, 32.9300),
    "Kimenyedde": (0.4560, 32.8900), "Mpatta": (0.2050, 32.8800), "Mpunge": (0.2600, 32.8400),
}
ENUMERATORS = list(range(101, 109))
FAST_ENUM = 107                          # planted: rushes interviews (possible fabrication)
FIELD_DAYS = [d for d in (datetime(2026, 11, 2) + timedelta(days=i) for i in range(14)) if d.weekday() < 5]
OUTCOMES = [(1, 0.78), (2, 0.03), (3, 0.04), (4, 0.08), (5, 0.03), (6, 0.02), (7, 0.02)]
FIRST_NAMES = ["Grace", "John", "Sarah", "Peter", "Ruth", "David", "Joan", "Brian", "Esther", "Moses", "Agnes",
               "Isaac", "Rose", "Paul", "Harriet", "Samuel", "Florence", "Robert", "Betty", "Joseph", "Annet",
               "Denis", "Prossy", "Ivan", "Juliet", "Ronald", "Brenda", "Henry", "Lydia", "Emmanuel"]
SURNAMES = ["Nakato", "Mukasa", "Namuli", "Ssempa", "Kato", "Nabirye", "Waiswa", "Babirye", "Lubega", "Nansubuga",
            "Kiggundu", "Namutebi", "Sserwadda", "Nalwoga", "Kasozi", "Nakimera", "Mutebi", "Nambi"]
MAX_ROSTER = 22


def surveycto_time(dt):
    """SurveyCTO export format, e.g. 'Nov 2, 2026 8:05:31 AM'."""
    return f"{dt:%b} {dt.day}, {dt.year} {dt.hour % 12 or 12}:{dt:%M:%S} {dt:%p}"


def main():
    rng = random.Random(SEED)
    new_key = lambda: f"uuid:{uuid.UUID(int=rng.getrandbits(128), version=4)}"
    planted = []

    # ---------------------------------------------------------------- sample (preload)
    ids = sorted(rng.sample(range(1001, 2000), 600))
    unused_ids = sorted(set(range(1001, 2000)) - set(ids))
    villages = list(VILLAGES)
    sample = []
    for i, hhid in enumerate(ids):
        v = villages[i // 50]
        lat, lon = VILLAGES[v]
        sample.append({"hhid": hhid, "village": v,
                       "head_name": f"{rng.choice(FIRST_NAMES)} {rng.choice(SURNAMES)}",
                       "vill_lat": lat, "vill_lon": lon, "enum_assigned": ENUMERATORS[i // 75]})

    # ---------------------------------------------------------------- one visit per sampled household
    rows = []
    for hh in sample:
        if rng.random() > 0.92:
            continue                                         # not visited yet
        outcome = rng.choices([o for o, _ in OUTCOMES], [p for _, p in OUTCOMES])[0]
        rows.append(make_submission(rng, new_key, hh, hh["enum_assigned"], outcome))

    # ---------------------------------------------------------------- planted problems
    completes = [r for r in rows if r["visit_outcome"] == 1]
    others = [r for r in completes if r["enum_id"] != FAST_ENUM]
    picks = iter(rng.sample(others, 60))

    for _ in range(3):                                       # same household submitted twice
        orig = next(picks)
        dup = dict(orig)
        dup["KEY"] = dup["instanceID"] = new_key()
        later = parse_time(orig["SubmissionDate"]) + timedelta(days=rng.randint(1, 2), minutes=rng.randint(5, 90))
        dup["SubmissionDate"], dup["starttime"] = surveycto_time(later), surveycto_time(later - timedelta(seconds=dup["duration"]))
        dup["endtime"] = surveycto_time(later)
        dup["text_audit"] = ""                               # second copy has no paradata file
        rows.append(dup)
        planted.append(("duplicates", orig["hhid"], orig["KEY"], "household submitted twice"))
        planted.append(("duplicates", dup["hhid"], dup["KEY"], "household submitted twice"))

    for bad_id in rng.sample(unused_ids, 2):                 # ID typed wrongly: not in the sample
        r = next(picks)
        r["hhid"] = bad_id
        r["hh_head_pre"] = r["village_pre"] = ""
        planted.append(("not_in_sample", bad_id, r["KEY"], "household ID not in the sample list"))

    for r in [x for x in completes if x["enum_id"] == FAST_ENUM]:
        planted.append(("durations", r["hhid"], r["KEY"], "too short (fast enumerator)"))
        planted.append(("textaudit", r["hhid"], r["KEY"], "consent read in under 3 seconds"))
    for _ in range(3):
        r = next(picks)
        set_duration(rng, r, rng.randint(7 * 60, 9 * 60 + 30))
        planted.append(("durations", r["hhid"], r["KEY"], "too short"))
    for _ in range(2):
        r = next(picks)
        set_duration(rng, r, rng.randint(130 * 60, 150 * 60))
        planted.append(("durations", r["hhid"], r["KEY"], "too long"))
    planted.append(("enumerators", None, None, f"enumerator {FAST_ENUM} much faster than the others"))

    r = next(picks); r["hhsize"] = 22; fill_roster(rng, r, 22)
    planted.append(("outliers", r["hhid"], r["KEY"], "hhsize = 22"))
    r = next(picks); r["n_nets"] = 18
    planted.append(("outliers", r["hhid"], r["KEY"], "n_nets = 18"))
    r = next(picks); r["resp_age"] = 104
    planted.append(("outliers", r["hhid"], r["KEY"], "resp_age = 104"))

    for _ in range(2):
        r = next(picks); r["nets_slept"] = r["hhsize"] + 3
        planted.append(("consistency", r["hhid"], r["KEY"], "nets_slept_gt_hhsize"))
    for _ in range(3):                                       # reported under-fives disagree with the roster
        r = next(x for x in picks if x["n_children_u5"] + 2 <= x["hhsize"] and x["n_children_u5"] >= 1)
        r["n_children_u5"] += 2                              # stays within the form's constraint (<= hhsize)
        planted.append(("consistency", r["hhid"], r["KEY"], "u5_count_differs_from_roster"))
    for _ in range(2):                                       # two heads listed in the roster
        r = next(x for x in picks if x["hhsize"] >= 2)
        r["member_rel_2"] = 1
        planted.append(("consistency", r["hhid"], r["KEY"], "not_exactly_one_head"))

    for _ in range(3):
        r = next(picks)
        r["gps-Latitude"] = round(r["gps-Latitude"] + rng.choice([-1, 1]) * rng.uniform(0.09, 0.15), 6)
        planted.append(("gps", r["hhid"], r["KEY"], "interview far from the sampled village"))

    rows.sort(key=lambda r: parse_time(r["SubmissionDate"]))

    # ---------------------------------------------------------------- text audits
    media = ROOT / "data" / "raw" / "media"
    media.mkdir(parents=True, exist_ok=True)
    for old in media.glob("TA_*.csv"):
        old.unlink()
    for r in rows:
        if r["text_audit"]:
            write_text_audit(rng, media / r["text_audit"].split("\\")[-1], r)

    # ---------------------------------------------------------------- back-checks
    in_sample = {hh["hhid"] for hh in sample}
    dup_keys = {k for c_, _, k, _ in planted if c_ == "duplicates"}
    bc_pool = [r for r in rows if r["visit_outcome"] == 1 and r["hhid"] in in_sample and r["KEY"] not in dup_keys]
    fast = [r for r in bc_pool if r["enum_id"] == FAST_ENUM]
    rest = [r for r in bc_pool if r["enum_id"] != FAST_ENUM]
    bc_rows = [make_backcheck(rng, new_key, r, fabricated=True) for r in rng.sample(fast, 8)]
    bc_rows += [make_backcheck(rng, new_key, r, fabricated=False) for r in rng.sample(rest, 40)]

    # ---------------------------------------------------------------- write everything
    write_csv(ROOT / "form" / "hh_preload.csv", sample, ["hhid", "village", "head_name", "vill_lat", "vill_lon",
                                                         "enum_assigned"])
    write_csv(ROOT / "data" / "raw" / "vht_household_survey_WIDE.csv", rows, survey_columns())
    write_csv(ROOT / "data" / "raw" / "vht_backcheck_WIDE.csv", bc_rows,
              ["SubmissionDate", "starttime", "endtime", "bc_id", "hhid", "hhsize", "roof", "n_nets", "vht_visit",
               "KEY"])
    write_csv(ROOT / "data" / "planted_issues.csv",
              [{"check": c_, "hhid": h if h is not None else "", "key": k or "", "what": w} for c_, h, k, w in planted],
              ["check", "hhid", "key", "what"])
    print(f"{len(rows)} submissions, {len(bc_rows)} back-checks, {len(planted)} planted issues")


def make_submission(rng, new_key, hh, enum_id, outcome):
    day = rng.choice(FIELD_DAYS)
    start = day + timedelta(hours=rng.randint(8, 16), minutes=rng.randint(0, 59), seconds=rng.randint(0, 59))
    r = {c_: "" for c_ in survey_columns()}
    key = new_key()
    r.update({"deviceid": f"collect:{enum_id}A{enum_id * 7 % 97:02d}", "enum_id": enum_id, "hhid": hh["hhid"],
              "hh_head_pre": hh["head_name"], "village_pre": hh["village"], "confirm_hh": 1,
              "contact": outcome if outcome >= 4 else 1, "visit_outcome": outcome, "instanceID": key,
              "formdef_version": "2611010000", "KEY": key})
    if outcome == 6 and rng.random() < 0.5:                  # some "not found" visits end at the confirmation
        r["confirm_hh"], r["contact"] = 0, ""
    if outcome == 1:
        minutes = min(55, max(18, rng.gauss(32, 7))) if enum_id != FAST_ENUM else rng.uniform(5, 9)
    elif outcome == 2:
        minutes = rng.uniform(10, 15)
    else:
        minutes = rng.uniform(1, 4)
    r["duration"] = int(minutes * 60)
    r["starttime"] = surveycto_time(start)
    r["endtime"] = r["SubmissionDate"] = surveycto_time(start + timedelta(seconds=r["duration"]))
    if outcome in (1, 2, 3):
        r["consent"] = 0 if outcome == 3 else 1
    if outcome in (1, 2):
        r["text_audit"] = f"media\\TA_{key.split(':')[1]}.csv"
        r["resp_age"] = int(min(75, max(18, rng.gauss(40, 12))))
        size = min(10, 1 + poisson(rng, 4))
        r["hhsize"] = size
        fill_roster(rng, r, size)
        r["n_nets"] = min(6, poisson(rng, size / 2))
        r["nets_slept"] = min(size, rng.randint(0, 2 * r["n_nets"]))
        if r["n_children_u5"] > 0:
            r["child_fever"] = int(rng.random() < 0.35)
            if r["child_fever"]:
                r["fever_tested"] = int(rng.random() < 0.7)
                r["first_care"] = rng.choices([1, 2, 3, 4, 5], [0.35, 0.35, 0.2, 0.03, 0.07])[0]
        r["vht_visit"] = int(rng.random() < 0.45)
        r["roof"] = rng.choices([1, 2, 3], [0.75, 0.15, 0.10])[0]
        lat, lon = hh["vill_lat"], hh["vill_lon"]
        r["gps-Latitude"] = round(lat + rng.gauss(0, 0.004), 6)
        r["gps-Longitude"] = round(lon + rng.gauss(0, 0.004), 6)
        r["gps-Altitude"] = round(rng.uniform(1100, 1250), 1)
        r["gps-Accuracy"] = round(rng.uniform(3, 15), 1)
        r["interview_done"] = 1 if outcome == 1 else 0
    return r


def fill_roster(rng, r, size):
    for i in range(1, MAX_ROSTER + 1):
        for f in ("member_name", "member_sex", "member_age", "member_rel"):
            r[f"{f}_{i}"] = ""
    head_age = max(18, r["resp_age"] if r["resp_age"] != "" else 40)
    members = [(1, head_age)]
    if size >= 2 and rng.random() < 0.7:
        members.append((2, max(18, head_age + rng.randint(-8, 8))))
    while len(members) < size:
        rel = rng.choices([3, 4, 5], [0.8, 0.15, 0.05])[0]
        members.append((rel, rng.randint(0, 17) if rel == 3 else rng.randint(0, 80)))
    for i, (rel, age) in enumerate(members, start=1):
        r[f"member_name_{i}"] = rng.choice(FIRST_NAMES)
        r[f"member_sex_{i}"] = rng.choice([1, 2])
        r[f"member_age_{i}"] = age
        r[f"member_rel_{i}"] = rel
    r["roster_count"] = size
    r["n_children_u5"] = sum(1 for _, a in members if a < 5)


def set_duration(rng, r, seconds):
    r["duration"] = seconds
    end = parse_time(r["SubmissionDate"])
    r["starttime"] = surveycto_time(end - timedelta(seconds=seconds))


def write_text_audit(rng, path, r):
    """SurveyCTO text audit: one row per field shown, with time spent on it."""
    fields = ["enum_id", "hhid", "confirm_hh", "contact", "consent", "interview/resp_age", "interview/hhsize"]
    size = r["hhsize"] or 0
    for i in range(1, size + 1):
        fields += [f"interview/roster[{i}]/member_{f}" for f in ("name", "sex", "age", "rel")]
    fields += ["interview/n_children_u5", "interview/n_nets", "interview/nets_slept", "interview/vht_visit",
               "interview/roof", "interview/gps", "interview/interview_done", "comments"]
    consent_secs = rng.randint(1, 2) if r["enum_id"] == FAST_ENUM else rng.randint(8, 40)
    weights = [rng.uniform(0.5, 2.0) for _ in fields]
    rest_total = max(len(fields), r["duration"] - consent_secs)
    secs = [max(1, round(rest_total * w / sum(weights))) for w in weights]
    secs[fields.index("consent")] = consent_secs
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["Field name", "Total duration (seconds)", "First appeared (seconds into survey)"])
        t = 0
        for f, s in zip(fields, secs):
            w.writerow([f, s, t])
            t += s


def make_backcheck(rng, new_key, r, fabricated):
    p = {"hhsize": 0.5, "roof": 0.4, "n_nets": 0.6, "vht_visit": 0.5} if fabricated else \
        {"hhsize": 0.05, "roof": 0.03, "n_nets": 0.10, "vht_visit": 0.12}
    bc = {"hhid": r["hhid"], "bc_id": rng.choice([201, 202, 203]), "KEY": new_key()}
    bc["hhsize"] = max(1, r["hhsize"] + rng.choice([-2, -1, 1, 2])) if rng.random() < p["hhsize"] else r["hhsize"]
    bc["roof"] = rng.choice([x for x in (1, 2, 3) if x != r["roof"]]) if rng.random() < p["roof"] else r["roof"]
    if rng.random() < p["n_nets"]:
        bc["n_nets"] = 1 if r["n_nets"] == 0 else r["n_nets"] + rng.choice([-1, 1])
    else:
        bc["n_nets"] = r["n_nets"]
    bc["vht_visit"] = 1 - r["vht_visit"] if rng.random() < p["vht_visit"] else r["vht_visit"]
    when = parse_time(r["SubmissionDate"]) + timedelta(days=rng.randint(2, 5), hours=rng.randint(0, 3))
    bc["starttime"] = surveycto_time(when - timedelta(minutes=10))
    bc["endtime"] = bc["SubmissionDate"] = surveycto_time(when)
    return bc


def survey_columns():
    cols = ["SubmissionDate", "starttime", "endtime", "deviceid", "duration", "text_audit", "enum_id", "hhid",
            "hh_head_pre", "village_pre", "confirm_hh", "contact", "consent", "resp_age", "hhsize", "roster_count"]
    for i in range(1, MAX_ROSTER + 1):
        cols += [f"member_name_{i}", f"member_sex_{i}", f"member_age_{i}", f"member_rel_{i}"]
    cols += ["n_children_u5", "n_nets", "nets_slept", "child_fever", "fever_tested", "first_care", "vht_visit",
             "roof", "gps-Latitude", "gps-Longitude", "gps-Altitude", "gps-Accuracy", "interview_done",
             "visit_outcome", "comments", "instanceID", "formdef_version", "KEY"]
    return cols


def parse_time(s):
    return datetime.strptime(s, "%b %d, %Y %I:%M:%S %p")


def poisson(rng, lam):
    """Knuth's method; fine for small means."""
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


def write_csv(path, rows, cols):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
