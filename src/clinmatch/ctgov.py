"""How much of real trial eligibility can a prescreening agent check from structured EHR data?

Recruiting interventional trials for eight common conditions are read from the ClinicalTrials.gov
API (v2, public domain). Each eligibility criterion (one bullet of the inclusion or exclusion list)
is put into one category by transparent rules, and each category is marked as checkable from
structured EHR fields, partly checkable, or needing a person (consent, capacity, investigator judgement).

Outputs: share of criteria in each category and checkability, by condition, inclusion vs exclusion and
phase; numeric thresholds found for common labs; and a random sample of 300 criteria (with the rule
label) for manual checking of the classifier.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

import requests

API = "https://clinicaltrials.gov/api/v2/studies"
CONDITIONS = ["type 2 diabetes", "hypertension", "heart failure", "chronic kidney disease",
              "COPD", "asthma", "major depressive disorder", "breast cancer"]
FIELDS = "NCTId,BriefTitle,Condition,EligibilityCriteria,MinimumAge,MaximumAge,Sex,Phase,StartDate,EnrollmentCount"

# Ordered: the first matching rule wins, so the narrower person-only categories come first.
RULES = [
    ("consent_or_capacity", r"\b(informed consent|consent form|willing|able to (understand|comply|read|follow)|"
                            r"comply with|cooperat|signed)\b"),
    ("investigator_judgement", r"\b(opinion of the (investigator|physician)|investigator('s)? (judg|discretion|opinion)|"
                               r"judg(e)?ment of the|considered (unsuitable|inappropriate)|clinically significant)\b"),
    ("participation_logistics", r"\b(participat\w* in (another|other|any) (clinical )?(trial|study)|enrolled in|"
                                r"investigational (drug|product|device)|life expectancy|reside|travel|internet|smartphone)\b"),
    ("pregnancy_contraception", r"\b(pregnan\w*|breast-?feeding|lactat\w*|contracepti\w*|childbearing)\b"),
    ("lab_or_vital_threshold", r"\b(hba1c|a1c|egfr|gfr|creatinine|bmi|body mass|blood pressure|systolic|diastolic|"
                               r"ejection fraction|lvef|fev1|potassium|alt|ast|bilirubin|hemoglobin|haemoglobin|"
                               r"platelet|neutrophil|ntprobnp|nt-probnp|bnp|ldl|triglycerid|glucose|uacr|albumin)\b"
                               r".*(\d|≥|≤|>|<|upper limit|uln)"),
    ("demographic", r"\b(aged?|years? (old|of age)|male|female|men|women)\b.*\d|^\s*(male|female|men|women)\b"),
    ("medication", r"\b(treat\w* with|taking|receiv\w*|use of|therapy|medication|insulin|metformin|sglt2|glp-1|"
                   r"statin|steroid|corticosteroid|anticoagul\w*|chemotherapy|dose|drug)\b"),
    ("procedure_or_event", r"\b(surgery|transplant|myocardial infarction|stroke|hospitali[sz]\w*|dialysis|"
                           r"radiotherapy|procedure|biopsy|admission)\b"),
    ("diagnosis_or_history", r"\b(diagnos\w*|history of|known|documented|confirmed|disease|disorder|cancer|"
                             r"diabetes|hypertension|failure|infection|hiv|hepatitis|syndrome|stage)\b"),
]
CHECKABLE = {"demographic": "structured", "lab_or_vital_threshold": "structured", "medication": "structured",
             "diagnosis_or_history": "structured", "procedure_or_event": "structured",
             "pregnancy_contraception": "partly", "participation_logistics": "person",
             "consent_or_capacity": "person", "investigator_judgement": "person", "other": "partly"}
LAB_PATTERNS = {"HbA1c (%)": r"(?:hba1c|a1c)[^.;\n]{0,40}?(\d{1,2}(?:\.\d)?)\s*%",
                "eGFR (mL/min/1.73m2)": r"e?gfr[^.;\n]{0,40}?(\d{2,3})",
                "BMI (kg/m2)": r"(?:bmi|body mass index)[^.;\n]{0,40}?(\d{2}(?:\.\d)?)",
                "LVEF (%)": r"(?:lvef|ejection fraction)[^.;\n]{0,40}?(\d{2})\s*%"}


def fetch(condition: str, max_studies: int, sleep=0.5) -> list[dict]:
    out, token = [], None
    while len(out) < max_studies:
        params = {"query.cond": condition, "filter.overallStatus": "RECRUITING",
                  "query.term": "AREA[StudyType]INTERVENTIONAL", "fields": FIELDS,
                  "pageSize": min(200, max_studies - len(out)), "format": "json"}
        if token:
            params["pageToken"] = token
        for k in range(5):
            try:
                r = requests.get(API, params=params, timeout=120); r.raise_for_status(); break
            except requests.RequestException as e:
                if k == 4:
                    raise
                print(f"  retry after {e}", flush=True); time.sleep(10 * (k + 1))
        j = r.json()
        out += j.get("studies", [])
        token = j.get("nextPageToken")
        if not token:
            break
        time.sleep(sleep)
    return out


def flatten(study: dict, condition: str) -> dict | None:
    p = study.get("protocolSection", {})
    elig = p.get("eligibilityModule", {})
    text = elig.get("eligibilityCriteria")
    if not text:
        return None
    design = p.get("designModule", {})
    return {"nct": p.get("identificationModule", {}).get("nctId"), "condition": condition, "criteria": text,
            "min_age": elig.get("minimumAge"), "max_age": elig.get("maximumAge"), "sex": elig.get("sex"),
            "phase": "/".join(design.get("phases", []) or ["NA"]),
            "start": (p.get("statusModule", {}).get("startDateStruct") or {}).get("date", "")}


def split_criteria(text: str) -> list[tuple[str, str]]:
    """(section, criterion) pairs. Sections start at 'Inclusion'/'Exclusion' headers; bullets or lines are criteria."""
    section, out = "inclusion", []
    for raw in text.replace("\r", "").split("\n"):
        line = raw.strip()
        low = line.lower()
        if not line:
            continue
        if re.match(r"^(key )?inclusion criteria", low):
            section = "inclusion"; continue
        if re.match(r"^(key )?exclusion criteria", low):
            section = "exclusion"; continue
        line = re.sub(r"^([*\-•·]|\d{1,2}[.)])\s*", "", line).strip()
        if len(line) >= 8 and not line.endswith(":"):
            out.append((section, line))
    return out


def classify(criterion: str) -> str:
    low = criterion.lower()
    for name, pat in RULES:
        if re.search(pat, low):
            return name
    return "other"


def thresholds(rows: list[dict]) -> dict:
    found = defaultdict(list)
    for r in rows:
        low = r["text"].lower()
        for lab, pat in LAB_PATTERNS.items():
            for m in re.finditer(pat, low):
                found[lab].append(float(m.group(1)))
    return {lab: {"n": len(v), "median": sorted(v)[len(v) // 2], "values_common": Counter(v).most_common(5)}
            for lab, v in found.items() if v}


def analyse(trials: list[dict], seed=0) -> tuple[dict, list[dict]]:
    rows = []
    for t in trials:
        for sec, c in split_criteria(t["criteria"]):
            cat = classify(c)
            rows.append({"nct": t["nct"], "condition": t["condition"], "phase": t["phase"], "section": sec,
                         "category": cat, "checkable": CHECKABLE[cat], "text": c})

    def shares(sub):
        n = len(sub)
        return {"criteria": n,
                "checkable": {k: round(v / n, 3) for k, v in Counter(r["checkable"] for r in sub).items()} if n else {},
                "category": {k: round(v / n, 3) for k, v in Counter(r["category"] for r in sub).most_common()} if n else {}}

    per_trial = Counter(r["nct"] for r in rows)
    fully = defaultdict(lambda: True)
    for r in rows:
        if r["section"] == "inclusion" and r["checkable"] != "structured":
            fully[r["nct"]] = False
    res = {"n_trials": len({t["nct"] for t in trials}), "n_criteria": len(rows),
           "criteria_per_trial_median": sorted(per_trial.values())[len(per_trial) // 2] if per_trial else 0,
           "all": shares(rows),
           "by_section": {s: shares([r for r in rows if r["section"] == s]) for s in ("inclusion", "exclusion")},
           "by_condition": {c: shares([r for r in rows if r["condition"] == c]) for c in sorted({r["condition"] for r in rows})},
           "share_trials_inclusion_fully_structured": round(sum(fully[n] for n in per_trial) / max(len(per_trial), 1), 3),
           "lab_thresholds": thresholds(rows)}
    sample = random.Random(seed).sample(rows, min(300, len(rows)))
    return res, sample


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-condition", type=int, default=400)
    ap.add_argument("--out", default="results/ctgov")
    a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    trials, seen = [], set()
    for c in CONDITIONS:
        got = [f for f in (flatten(s, c) for s in fetch(c, a.per_condition)) if f and f["nct"] not in seen]
        seen |= {g["nct"] for g in got}
        print(f"{c}: {len(got)} trials", flush=True)
        trials += got
    (out / "trials.jsonl").write_text("\n".join(json.dumps(t) for t in trials))
    res, sample = analyse(trials)
    res["retrieved"] = time.strftime("%Y-%m-%d")
    (out / "summary.json").write_text(json.dumps(res, indent=1))
    with open(out / "criteria_sample_for_checking.csv", "w") as f:
        import csv
        w = csv.DictWriter(f, fieldnames=["nct", "condition", "section", "category", "checkable", "text", "correct_category"])
        w.writeheader()
        for r in sample:
            w.writerow({k: r.get(k, "") for k in w.fieldnames if k != "phase"})
    print(json.dumps({k: res[k] for k in ("n_trials", "n_criteria", "share_trials_inclusion_fully_structured")}, indent=1))
    print(json.dumps(res["all"], indent=1))


if __name__ == "__main__":
    main()
