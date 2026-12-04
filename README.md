# ClinMatch: Clinical-Trial Prescreening Agents

Version `0.1.0`

**A multi-agent research platform prototype for auditable clinical-trial prescreening.**

ClinMatch explores how agentic workflows can convert structured eligibility criteria into traceable candidate evaluations, expose missing information, flag consent status and route every potential candidate to human review.

## Why this is a substantial project
- Multi-agent orchestration with separated responsibilities.
- Structured synthetic patient and trial-protocol records.
- Criterion-by-criterion eligibility trace.
- Explicit uncertainty and abstention states.
- Consent and data-quality safety checks.
- Reproducible JSON benchmark export.
- Research protocol with baselines, metrics and evaluation plan.

## Workflow
1. Intake and deduplication
2. Trial protocol parsing
3. Eligibility criteria evaluation
4. Evidence trace generation
5. Safety, consent and equity audit
6. Mandatory human review gate

## Setup (macOS, Python 3.11)
```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
pytest -q
```

## Run
```bash
clinmatch demo
clinmatch benchmark --output reports/benchmark.json
```

## Suggested GitHub repository
`clinmatch-agenticresearch`

## Safety and scope
All included profiles and protocols are fictional. This is not a medical device or clinical decision-support system. It does not assess real patient eligibility, recommend treatment, diagnose disease, access medical records, contact patients or enrol participants. No real-world clinical action may be based on its output. Qualified clinical research staff and trial sites must independently verify all criteria and decisions.
