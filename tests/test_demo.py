import glob
import hashlib
import importlib.util
import io
import shutil
import subprocess
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


simulate = load("simulate", "simulate/simulate.py")
reference = load("reference_checks", "simulate/reference_checks.py")
forms = load("build_forms", "form/build_forms.py")


def digest(paths):
    h = hashlib.sha256()
    for p in paths:
        h.update(p.read_bytes())
    return h.hexdigest()


def test_simulation_is_reproducible():
    files = [ROOT / "data/raw/vht_household_survey_WIDE.csv", ROOT / "data/raw/vht_backcheck_WIDE.csv",
             ROOT / "form/hh_preload.csv", ROOT / "data/planted_issues.csv"]
    before = digest(files)
    simulate.main()
    assert digest(files) == before, "committed data differ from what simulate.py produces"


def test_every_planted_issue_is_flagged():
    s, pre, bc = reference.load()
    results = reference.run(s, pre, bc, reference.thresholds())
    planted = pd.read_csv(ROOT / "data/planted_issues.csv")
    for check, rows in planted.groupby("check"):
        if check == "enumerators":
            flagged = results["enumerators"].query("flag != ''").enum_id.tolist()
            assert flagged == [simulate.FAST_ENUM]
        else:
            assert set(rows.key) <= set(results[check].key), check


def test_expected_files_are_current():
    s, pre, bc = reference.load()
    results = reference.run(s, pre, bc, reference.thresholds())
    for name, df in results.items():
        committed = pd.read_csv(ROOT / f"data/expected/{name}.csv")
        fresh = df.reset_index(drop=True)
        pd.testing.assert_frame_equal(committed, pd.read_csv(io.StringIO(fresh.to_csv(index=False))),
                                      check_dtype=False, obj=name)


def test_thresholds_come_from_the_shared_config_file():
    t = reference.thresholds()
    assert t == {"min_minutes": 10, "max_minutes": 120, "enum_speed_ratio": 0.5, "outlier_sd": 3,
                 "gps_max_km": 5, "consent_min_seconds": 3}


def test_form_converts_to_xform(tmp_path):
    pyxform = pytest.importorskip("pyxform")
    from pyxform.xls2xform import convert
    from openpyxl import load_workbook

    forms.write_form(tmp_path / "survey.xlsx", forms.SURVEY, forms.CHOICES, "t", "t")
    wb = load_workbook(tmp_path / "survey.xlsx")
    ws = wb["survey"]
    # pyxform follows ODK conventions: 'label::English' headers, and no SurveyCTO-only 'text audit' type
    for cell in ws[1]:
        if cell.value and ":" in cell.value and "::" not in cell.value:
            cell.value = cell.value.replace(":", "::", 1)
    for row in range(ws.max_row, 1, -1):
        if ws.cell(row, 1).value == "text audit":
            ws.delete_rows(row)
    for sheet in ("choices",):
        for cell in wb[sheet][1]:
            if cell.value and cell.value.startswith("label:") and "::" not in cell.value:
                cell.value = cell.value.replace(":", "::", 1)
    wb.save(tmp_path / "odk.xlsx")
    result = convert(xlsform=str(tmp_path / "odk.xlsx"), validate=False)
    assert "<h:html" in result.xform


def test_compare_script_accepts_matching_output_and_rejects_a_difference(tmp_path, monkeypatch):
    compare = load("compare_output", "simulate/compare_output.py")
    fake_r = tmp_path / "checks"
    shutil.copytree(ROOT / "data/expected", fake_r)
    monkeypatch.setattr(compare, "OUTPUT", fake_r)
    with pytest.raises(SystemExit) as ok:
        compare.main()
    assert ok.value.code == 0
    df = pd.read_csv(fake_r / "gps.csv").iloc[1:]          # drop one flagged interview
    df.to_csv(fake_r / "gps.csv", index=False)
    with pytest.raises(SystemExit) as bad:
        compare.main()
    assert bad.value.code == 1


def rscript():
    found = shutil.which("Rscript") or next(iter(sorted(glob.glob("C:/Program Files/R/R-*/bin/Rscript.exe"))), None)
    return found


def test_r_checks_match_the_reference():
    r = rscript()
    if r is None:
        pytest.skip("R is not installed")
    run = subprocess.run([r, "R/00_run_all.R"], cwd=ROOT, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    compare = load("compare_output", "simulate/compare_output.py")
    with pytest.raises(SystemExit) as result:
        compare.main()
    assert result.value.code == 0
