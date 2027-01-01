"""Protocol deviations after enrolment (TrialDeviation): checks participant records against the protocol and links
every finding to the clause it breaks.

Checks, each with its ICH E6 (GCP) reason:

    consent       a study procedure or randomisation before the consent date (major)
    version       consent signed on a protocol/consent version that was no longer current that day (major)
    eligibility   a screening value outside a numeric inclusion range or inside an exclusion range, or the age
                  outside the protocol limits (major); a value needed for a criterion that is missing (to verify)
    window        a visit outside its window, e.g. "Day 14 ± 3" (minor)
    missed        a scheduled visit with no date although its window has closed (minor)

Numeric criteria are read from the protocol's own eligibility text with the same criterion splitter as the
prescreening study ("HbA1c ≥ 7.0% and ≤ 10.5%", "eGFR < 30"). Criteria that cannot be read into a number are listed
for a person, never guessed. Findings are proposals for the study team and monitor; nothing is reported to a sponsor
or ethics committee automatically.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from .ctgov import split_criteria

ANALYTES = {
    "hba1c": r"hba1c|a1c|glycated ha?emoglobin", "egfr": r"egfr|e-gfr|estimated gfr",
    "bmi": r"bmi|body mass index", "sbp": r"systolic", "dbp": r"diastolic",
    "alt": r"\balt\b|alanine aminotransferase", "potassium": r"potassium|\bk\+", "lvef": r"lvef|ejection fraction",
    "hemoglobin": r"ha?emoglobin(?! a1c)|\bhb\b",
}
OPS = {"≥": ">=", ">=": ">=", "≤": "<=", "<=": "<=", ">": ">", "<": "<", "at least": ">=", "no more than": "<=",
       "greater than": ">", "less than": "<", "above": ">", "below": "<"}
NUM = r"(\d+(?:\.\d+)?)"
CMP = re.compile(r"(≥|≤|>=|<=|>|<|at least|no more than|greater than|less than|above|below)\s*" + NUM, re.IGNORECASE)
BETWEEN = re.compile(r"between\s+" + NUM + r"\s*(?:%|[a-z/²0-9.]+)?\s+and\s+" + NUM, re.IGNORECASE)
WINDOW = re.compile(r"day\s*(-?\d+)\s*(?:±|\+/-|\+-)\s*(\d+)", re.IGNORECASE)


@dataclass
class Rule:
    kind: str                 # inclusion | exclusion
    analyte: str
    lo: float | None
    hi: float | None
    lo_open: bool
    hi_open: bool
    clause: str

    def inside(self, v: float) -> bool:
        ok_lo = self.lo is None or (v > self.lo if self.lo_open else v >= self.lo)
        ok_hi = self.hi is None or (v < self.hi if self.hi_open else v <= self.hi)
        return ok_lo and ok_hi


@dataclass
class Visit:
    name: str
    day: int
    window: int


@dataclass
class Protocol:
    rules: list[Rule]
    unread: list[str]
    visits: list[Visit]
    min_age: float | None = None
    max_age: float | None = None
    versions: list[tuple[str, date]] = field(default_factory=list)     # (version, effective from), oldest first


@dataclass
class Finding:
    participant: str
    check: str
    severity: str             # major | minor | to verify
    text: str
    clause: str


def read_rules(eligibility: str) -> tuple[list[Rule], list[str]]:
    rules, unread = [], []
    for kind, crit in split_criteria(eligibility):
        low = crit.lower()
        hit = [a for a, rx in ANALYTES.items() if re.search(rx, low)]
        if not hit:
            continue
        a = hit[0]
        b = BETWEEN.search(crit)
        cmps = [(OPS[m.group(1).lower()], float(m.group(2))) for m in CMP.finditer(crit)]
        lo = hi = None
        lo_open = hi_open = False
        if b:
            lo, hi = float(b.group(1)), float(b.group(2))
        for op, v in cmps:
            if op in (">=", ">"):
                lo, lo_open = v, op == ">"
            else:
                hi, hi_open = v, op == "<"
        if lo is None and hi is None:
            unread.append(crit)
            continue
        rules.append(Rule("exclusion" if kind.lower().startswith("ex") else "inclusion", a, lo, hi, lo_open,
                          hi_open, crit))
    return rules, unread


def read_visits(schedule: str) -> list[Visit]:
    out = []
    for line in schedule.splitlines():
        m = WINDOW.search(line)
        if m:
            name = line.split(":")[0].strip() if ":" in line else line[: m.start()].strip(" -")
            out.append(Visit(name or f"Day {m.group(1)}", int(m.group(1)), int(m.group(2))))
    return out


def _d(s: str) -> date | None:
    return date.fromisoformat(s) if s else None


def check(protocol: Protocol, participants: Path, today: date) -> list[Finding]:
    """participants CSV: id, age, consent_date, consent_version, randomised, first_procedure, one column per analyte
    (hba1c, egfr, ...), and one date column per visit name."""
    out = []
    with open(participants, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        pid = r["id"]
        consent = _d(r.get("consent_date", ""))
        for col in ("first_procedure", "randomised"):
            d = _d(r.get(col, ""))
            if d and (consent is None or d < consent):
                when = "with no consent date" if consent is None else f"{(consent - d).days} day(s) before consent"
                out.append(Finding(pid, "consent", "major", f"{col.replace('_', ' ')} on {d} {when}",
                                   "ICH E6: consent before any study procedure"))
        if consent and protocol.versions and r.get("consent_version"):
            current = [v for v, eff in protocol.versions if eff <= consent]
            if current and r["consent_version"] != current[-1]:
                out.append(Finding(pid, "version", "major", f"consented on version {r['consent_version']} on "
                                   f"{consent}, when version {current[-1]} was current", "consent form versions"))
        if r.get("age"):
            age = float(r["age"])
            if (protocol.min_age is not None and age < protocol.min_age) or \
                    (protocol.max_age is not None and age > protocol.max_age):
                out.append(Finding(pid, "eligibility", "major", f"age {age:g} outside {protocol.min_age:g}–"
                                   f"{protocol.max_age:g}", "age limits"))
        for rule in protocol.rules:
            raw = r.get(rule.analyte, "")
            if raw == "":
                out.append(Finding(pid, "eligibility", "to verify", f"no screening value for {rule.analyte}",
                                   rule.clause))
                continue
            v = float(raw)
            bad = (rule.kind == "inclusion" and not rule.inside(v)) or (rule.kind == "exclusion" and rule.inside(v))
            if bad:
                out.append(Finding(pid, "eligibility", "major", f"{rule.analyte} {v:g} breaks the {rule.kind} "
                                   "criterion", rule.clause))
        day0 = _d(r.get("randomised", ""))
        if day0:
            for v in protocol.visits:
                due = day0 + timedelta(days=v.day)
                got = _d(r.get(v.name, ""))
                if got is None:
                    if today > due + timedelta(days=v.window):
                        out.append(Finding(pid, "missed", "minor", f"{v.name} not done; window closed "
                                           f"{due + timedelta(days=v.window)}", f"{v.name}: Day {v.day} ± {v.window}"))
                elif abs((got - due).days) > v.window:
                    out.append(Finding(pid, "window", "minor", f"{v.name} on {got}, {(got - due).days:+d} days from "
                                       f"Day {v.day} (window ± {v.window})", f"{v.name}: Day {v.day} ± {v.window}"))
    sev = {"major": 0, "minor": 1, "to verify": 2}
    return sorted(out, key=lambda x: (sev[x.severity], x.participant, x.check))


def markdown(findings: list[Finding], unread: list[str]) -> str:
    out = ["# Protocol deviation log (proposed)", "",
           f"{sum(f.severity == 'major' for f in findings)} major, {sum(f.severity == 'minor' for f in findings)} "
           f"minor, {sum(f.severity == 'to verify' for f in findings)} to verify.", "",
           "| Participant | Check | Severity | Finding | Clause |", "|---|---|---|---|---|"]
    out += [f"| {f.participant} | {f.check} | {f.severity} | {f.text} | {f.clause} |" for f in findings]
    if unread:
        out += ["", "## Criteria not read into numbers (check by hand)", ""] + [f"- {c}" for c in unread]
    out += ["", "For the study team and monitor to confirm; nothing has been reported.", ""]
    return "\n".join(out)
