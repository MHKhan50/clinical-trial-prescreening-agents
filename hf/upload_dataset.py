"""Upload the labelled eligibility criteria to the Hugging Face dataset MHkhan50/clinicaltrials-eligibility-checkability.

    python3 scripts/export_criteria.py     # writes results/ctgov/criteria_labelled.csv.gz (already in the repo)
    python3 hf/upload_dataset.py            # dry run
    python3 hf/upload_dataset.py --apply    # upload (needs `hf auth login`)
"""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "MHkhan50/clinicaltrials-eligibility-checkability"
FILES = [(ROOT / "hf" / "README.md", "README.md"),
         (ROOT / "results/ctgov/criteria_labelled.csv.gz", "criteria_labelled.csv.gz"),
         (ROOT / "results/ctgov/trials.jsonl.gz", "trials.jsonl.gz"),
         (ROOT / "results/ctgov/criteria_sample_for_checking.csv", "criteria_sample_for_checking.csv"),
         (ROOT / "results/ctgov/checkability.png", "checkability.png")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    for local, path in FILES:
        print(f"{path}: {local.stat().st_size:,} bytes")
    if not a.apply:
        print("dry run (add --apply to upload)")
        return
    from huggingface_hub import CommitOperationAdd, HfApi
    api = HfApi()
    api.create_repo(REPO, repo_type="dataset", exist_ok=True)
    api.create_commit(repo_id=REPO, repo_type="dataset",
                      operations=[CommitOperationAdd(path_in_repo=p, path_or_fileobj=str(f)) for f, p in FILES],
                      commit_message="Eligibility criteria labelled by EHR checkability (2,822 trials, 49,563 criteria)")
    print(f"done: https://huggingface.co/datasets/{REPO}")


if __name__ == "__main__":
    main()
