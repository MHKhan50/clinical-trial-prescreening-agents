"""Write every classified eligibility criterion to results/ctgov/criteria_labelled.csv.gz.

Uses the stored trial records (results/ctgov/trials.jsonl.gz) and the same rules as src/clinmatch/ctgov.py, and checks
that the totals match results/ctgov/summary.json before writing.

    python scripts/export_criteria.py
"""
import csv, gzip, io, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from clinmatch.ctgov import CHECKABLE, classify, split_criteria  # noqa: E402

trials = [json.loads(x) for x in gzip.open(ROOT / "results/ctgov/trials.jsonl.gz", "rt", encoding="utf-8")]
rows = []
for t in trials:
    for i, (sec, c) in enumerate(split_criteria(t["criteria"])):
        cat = classify(c)
        rows.append({"nct": t["nct"], "condition": t["condition"], "phase": t["phase"], "section": sec, "order": i,
                     "category": cat, "checkable": CHECKABLE[cat], "text": c})
ref = json.loads((ROOT / "results/ctgov/summary.json").read_text())
assert len(rows) == ref["n_criteria"], (len(rows), ref["n_criteria"])
assert len({r["nct"] for r in rows}) <= ref["n_trials"]
out = ROOT / "results/ctgov/criteria_labelled.csv.gz"
with gzip.open(out, "wt", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(f"{len(rows):,} criteria from {len(trials):,} trials -> {out.relative_to(ROOT)}")
