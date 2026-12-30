from datetime import date
from pathlib import Path

from clinmatch import deviation as dv
from clinmatch.cli import main

EX = Path(__file__).resolve().parents[1] / "examples" / "deviation"


def protocol():
    rules, unread = dv.read_rules((EX / "eligibility.txt").read_text())
    return dv.Protocol(rules, unread, dv.read_visits((EX / "schedule.txt").read_text()), 18, 75,
                       [("1.0", date(2026, 10, 1)), ("2.0", date(2027, 1, 1))])


def test_numeric_criteria_are_read_from_the_text():
    rules, unread = dv.read_rules((EX / "eligibility.txt").read_text())
    got = {(r.kind, r.analyte): (r.lo, r.hi, r.lo_open, r.hi_open) for r in rules}
    assert got[("inclusion", "hba1c")] == (7.0, 10.5, False, False)
    assert got[("inclusion", "egfr")] == (45.0, None, False, False)
    assert got[("exclusion", "alt")] == (120.0, None, True, False)
    assert got[("exclusion", "sbp")] == (160.0, None, False, False)
    assert unread == []                                   # "History of pancreatitis" names no analyte


def test_visit_windows():
    assert [(v.name, v.day, v.window) for v in dv.read_visits("Visit 2: Day 14 ± 3\nVisit 4: Day 84 +/- 7")] == \
        [("Visit 2", 14, 3), ("Visit 4", 84, 7)]


def test_planted_deviations_are_found_and_clean_participant_has_none():
    found = dv.check(protocol(), EX / "participants.csv", date(2027, 5, 1))
    got = {(f.participant, f.check, f.severity) for f in found}
    assert ("P02", "version", "major") in got
    assert ("P03", "consent", "major") in got and ("P03", "eligibility", "major") in got
    assert {("P04", "eligibility", "major"), ("P04", "window", "minor"), ("P04", "missed", "minor")} <= got
    assert ("P05", "eligibility", "major") in got and ("P05", "eligibility", "to verify") in got
    assert not any(f.participant == "P01" for f in found)
    assert found[0].severity == "major" and found[-1].severity == "to verify"


def test_open_window_is_not_yet_missed():
    found = dv.check(protocol(), EX / "participants.csv", date(2027, 5, 1))
    assert not any(f.participant == "P05" and f.check == "missed" for f in found)     # closes 5 May


def test_cli(tmp_path):
    out = tmp_path / "dev.md"
    main(["deviations", "--eligibility", str(EX / "eligibility.txt"), "--schedule", str(EX / "schedule.txt"),
          "--participants", str(EX / "participants.csv"), "--min-age", "18", "--max-age", "75",
          "--version", "1.0=2026-10-01", "--version", "2.0=2027-01-01", "--today", "2027-05-01", "--output", str(out)])
    text = out.read_text()
    assert "P03" in text and "major" in text
