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
CMP = r"(≥|≤|>|<|=|\\<|\\>|upper limit|uln|between \d|\d+(\.\d+)?\s*(%|mg|mmol|µmol|umol|ml/min|kg/m|mmhg|g/l|g/dl|x ?10|k/|cells|/mcl|/ul))"
LABS = (r"hba1c|a1c|egfr|gfr|creatinine|bmi|body mass|blood pressure|systolic|diastolic|sbp|dbp|ejection fraction|lvef|"
        r"fev1|fvc|dlco|potassium|sodium|alt|ast|bilirubin|hemoglobin|haemoglobin|hb|platelets?|neutrophils?|anc|wbc|"
        r"white blood cell|inr|ntprobnp|nt-probnp|bnp|ldl|triglycerid\w*|glucose|uacr|albumin|saturation|spo2|pawp|"
        r"heart rate|qtc?|troponin|tsh|lipase|amylase")
SCORES = (r"hamd|ham-d|hdrs|madrs|ces-d|phq-?9|gad-?7|ecog|nyha|karnofsky|mmse|mini mental|moca|c-ssrs|columbia|"
          r"6mwt|six-minute|6-minute|cat score|mmrc|act score|acq|edss|apache|child-pugh|charlson|score of")

# Ordered: the first matching rule wins, so the narrower person-only categories come first.
RULES = [
    ("consent_or_capacity", r"\b(informed consent|written consent|given consent|consent to participate|consent form|assent|"
                            r"willing\w*|able to (understand|comply|read|follow|give)|comply with|cooperat\w*|signed)\b"),
    ("investigator_judgement", r"\b(opinion of the (investigator|physician|interventionalist|principal investigator)|"
                               r"investigator('s)? (judg\w*|discretion|opinion|assessment)|judg(e)?ment of the|"
                               r"in the judg(e)?ment|considered (unsuitable|inappropriate)|as judged by|per study physicians)\b"),
    ("participation_logistics", r"\b(participat\w* in (another|other|any)|other (clinical )?(trial|stud(y|ies))|enrolled in|"
                                r"investigational (drug|product|device|agent)|previous(ly)? (randomi[sz]\w*|entered)|"
                                r"life expectancy|reside|travel|internet|smartphone|speak|language|english|french|"
                                r"insurance|social security|study fee|availab\w* for)\b"),
    ("pregnancy_contraception", r"\b(pregnan\w*|breast-?feeding|lactat\w*|contracepti\w*|childbearing|postpartum)\b"),
    ("clinical_score", r"\b(" + SCORES + r")\b"),
    ("lab_or_vital_threshold", r"\b(" + LABS + r")\b.*" + CMP),
    ("demographic", r"\b(age[sd]?|years? (old|of age)|younger than|older than)\b.*\d|^\s*(male|female|men|women)\b"),
    ("substance_or_lifestyle", r"\b(alcohol|substance|drug (abuse|dependence|use)|smok\w*|tobacco|exercise|diet|"
                               r"physical activity|recreational)\b"),
    ("medication", r"\b(treat\w* with|taking|receiv\w*|use of|therapy|medication|insulin|metformin|sglt2i?|glp-1|"
                   r"statins?|steroids?|corticosteroids?|anticoagul\w*|chemotherapy|dose|inhibitors?|agonists?|"
                   r"antagonists?|diuretics?|ocs|ics|laba|antidepressant\w*|beta-?blockers?|β-blockers?)\b"),
    ("procedure_or_event", r"\b(surgery|surgical|transplant\w*|myocardial infarction|stroke|tia|hospitali[sz]\w*|"
                           r"dialysis|radiotherapy|procedure|biopsy|admission|admitted|thrombectomy|bypass|"
                           r"percutaneous|implant\w*|pacemaker|amputat\w*)\b"),
    ("diagnosis_or_history", r"\b(diagnos\w*|history of|known|documented|confirmed|disease|disorder|cancer|carcinoma|"
                             r"malignan\w*|tumou?r|diabetes|hypertension|failure|insufficiency|infection|hiv|hepatitis|"
                             r"syndrome|stage|allerg\w*|hypersensitivity|psychosis|psychotic|psychiatric|seizures?|"
                             r"anemia|anaemia|deficiency|metasta\w*|copd|asthma|injury|ulcer|thrombus|thrombosis|"
                             r"\w+itis|\w+opathy|\w+osis)\b"),
]
CHECKABLE = {"demographic": "structured", "lab_or_vital_threshold": "structured", "medication": "structured",
             "diagnosis_or_history": "structured", "procedure_or_event": "structured",
             "pregnancy_contraception": "partly", "clinical_score": "partly", "substance_or_lifestyle": "partly",
             "participation_logistics": "person", "consent_or_capacity": "person", "investigator_judgement": "person",
             "other": "partly"}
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
