"""Prescreening worksheet for one trial: which criteria the record can answer, and which need a person.

    python -m clinmatch.worksheet NCT01234567 --out worksheet.csv      # fetches the trial from ClinicalTrials.gov
    python -m clinmatch.worksheet criteria.txt --out worksheet.csv     # or the criteria text, pasted into a file

Each criterion is classified with the study's rules (src/clinmatch/ctgov.py) and labelled "from the record",
"partly" or "a person must check". Structured criteria come first so a coordinator can fill them from the EHR, and
the worksheet has an empty answer column for every criterion. The header gives the trial's own ceiling: the
share of its criteria a record could decide at all (the study's measure). Nothing is decided here; a person
fills the answers and the investigator confirms eligibility.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import urllib.request
from pathlib import Path

from .ctgov import API, CHECKABLE, classify, split_criteria

LABEL = {"structured": "from the record", "partly": "partly", "person": "a person must check"}
ORDER = {"structured": 0, "partly": 1, "person": 2}


def fetch_trial(nct: str) -> dict:
    url = f"{API}/{nct}?format=json"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "clinmatch"}), timeout=30) as r:
        s = json.loads(r.read().decode())
    ps = s["protocolSection"]
    return {"id": nct, "title": ps["identificationModule"].get("briefTitle", ""),
            "criteria": ps.get("eligibilityModule", {}).get("eligibilityCriteria", "")}


def worksheet(criteria_text: str):
    rows = []
    for n, (section, text) in enumerate(split_criteria(criteria_text), 1):
        cat = classify(text)
        level = CHECKABLE[cat]
        rows.append({"no": n, "section": section, "criterion": text, "category": cat, "source": LABEL[level],
                     "answer": "", "_order": ORDER[level]})
    rows.sort(key=lambda r: (r["_order"], r["no"]))
    for r in rows:
        r.pop("_order")
    share = sum(r["source"] == LABEL["structured"] for r in rows) / max(1, len(rows))
    return rows, share


def main(argv=None):
    ap = argparse.ArgumentParser(prog="clinmatch.worksheet")
    ap.add_argument("trial", help="an NCT id, or a text file with the eligibility criteria")
    ap.add_argument("--out", default="worksheet.csv")
    a = ap.parse_args(argv)
    if re.fullmatch(r"NCT\d{8}", a.trial.upper()):
        t = fetch_trial(a.trial.upper())
    else:
        t = {"id": Path(a.trial).stem, "title": "", "criteria": Path(a.trial).read_text(encoding="utf-8")}
    rows, share = worksheet(t["criteria"])
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["no", "section", "criterion", "category", "source", "answer"])
        w.writeheader()
        w.writerows(rows)
    if t.get("id"):
        print(f"{t['id']} {t['title']}".strip())
    print(f"{len(rows)} criteria; {share:.0%} can be answered from the record, the rest partly or by a person "
          f"-> {a.out}")
    print("The worksheet decides nothing: a person fills the answers and the investigator confirms eligibility.")
    return rows, share


if __name__ == "__main__":
    main()
