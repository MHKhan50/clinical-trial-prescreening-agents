import json
from pathlib import Path

from clinmatch import match as M
from clinmatch.cli import main

EX = Path(__file__).resolve().parents[1] / "examples" / "match"


def data():
    return M.read_patients(EX / "patients.csv"), M.read_trials(EX / "trials.json")


def test_codes_units_distance():
    assert M.condition_names(["E11.9", "38341003", "Asthma"]) == {"type 2 diabetes", "hypertension", "asthma"}
    assert M.to_unit("hba1c", 64, "mmol/mol", "HbA1c between 7% and 10%") == 8.01
    assert M.to_unit("hba1c", 8.0, "%", "HbA1c above 53 mmol/mol") == 63.9
    assert M.to_unit("creatinine", 177, "umol/l", "creatinine above 1.5 mg/dL") == 2.0
    assert 65 < M.km(55.86, -4.25, 55.95, -3.19) < 70


def test_matching_explains_every_criterion():
    P, T = data()
    m = {(r["patient"], r["trial"]): r for r in M.match_all(P, T)}
    p1 = m[("P1", "DEMO-T2D-01")]
    assert p1["verdict"].startswith("possible") and p1["not_met"] == 0
    why = {d["criterion"]: d for d in p1["details"]}
    assert why["BMI 25 kg/m2 or above"]["status"] == "met"
    assert why["HbA1c between 7.0% and 10.5%"]["why"] == "hba1c 8.01"
    assert m[("P4", "DEMO-T2D-01")]["verdict"] == "not eligible"
    assert any(d["status"] == "not met" and "egfr" in d["why"] for d in m[("P4", "DEMO-T2D-01")]["details"])
    assert m[("P3", "DEMO-T2D-01")]["verdict"] == "not eligible"
    assert m[("P2", "DEMO-HTN-02")]["verdict"] == "not eligible"
    assert m[("P1", "DEMO-T2D-01")]["nearest_site_km"] < 5
    far = M.match_all(P, T, max_km=10)
    assert any("km away" in r["verdict"] for r in far)


def test_reports(tmp_path):
    P, T = data()
    res = M.match_all(P, T)
    f = M.funnel(res, "DEMO-T2D-01")
    assert f["screened"] == 4 and f["possible"] == 2
    assert M.top_excluders(res, "DEMO-T2D-01")
    assert M.equity(res, P, "DEMO-T2D-01", "area", min_n=1)
    s = M.doctor_summary(res[0], {t.id: t for t in T}[res[0]["trial"]])
    assert "investigator confirms" in s
    assert "marzi" in M.patient_text(T[0], "ur-roman")
    M.audit(tmp_path / "a.jsonl", "nurse", res)
    lines = [json.loads(x) for x in (tmp_path / "a.jsonl").read_text().splitlines()]
    assert len(lines) == len(res) and lines[1]["prev"] == lines[0]["hash"]
    assert "#5BAE5B" in M.dashboard(res, T)


def test_cli(tmp_path):
    assert main(["match", "--patients", str(EX / "patients.csv"), "--trials", str(EX / "trials.json"), "--salt", "s",
                 "--out", str(tmp_path)]) == 0
    for f in ("matches.json", "matches.xlsx", "dashboard.html", "summary.md", "matches_masked.json", "audit.jsonl"):
        assert (tmp_path / f).exists(), f
    assert list((tmp_path / "doctor").glob("*.md"))
