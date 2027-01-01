# ClinMatch: Clinical-Trial Prescreening Agents

[![tests](https://github.com/MHKhan50/clinical-trial-prescreening-agents/actions/workflows/tests.yml/badge.svg)](https://github.com/MHKhan50/clinical-trial-prescreening-agents/actions/workflows/tests.yml)

Version `0.1.0`

**A multi-agent research platform prototype for auditable clinical-trial prescreening.**

ClinMatch explores how agentic workflows can convert structured eligibility criteria into traceable candidate evaluations, expose missing information, flag consent status and route every potential candidate to human review.

**Main finding (real data):** About half of the criteria can be checked from structured data.

## Matching a clinic's patients to several trials

`clinmatch match` screens a clinic's own patient list against several trials at once; the study and its results
are unchanged. It never enrols anyone: every possible candidate goes to a person, and the investigator decides.

```bash
clinmatch match --patients examples/match/patients.csv --trials examples/match/trials.json --max-km 50 --salt SECRET
```

| Part | What it does |
|---|---|
| Criteria | each criterion is met, not met or unknown, with the reason; lab thresholds in either order ("HbA1c between 7% and 10.5%", "BMI 25 or above"); named conditions, including exclusions |
| Codes and units | conditions in ICD-10 or SNOMED CT recognised; HbA1c % and mmol/mol, creatinine µmol/L and mg/dL converted to the criterion's unit |
| Distance | nearest trial site in km; candidates beyond a set distance flagged |
| For people | a one-page summary per candidate for the doctor (not met, unknown, met), and a short invitation text in English or Roman Urdu that says taking part is a choice |
| Oversight | screened, possible and not-eligible counts per trial; the criteria that rule most people out; the possible share by group (small groups hidden) |
| Care with data | an Excel workbook (summary and every criterion), a masked summary for sharing, and a hash-chained log of every decision |

## Easy start (no terminal needed)

1. Download this repository (green **Code** button → **Download ZIP**) and unzip it, or clone it.
2. On a Mac, double-click **`start.command`** (the first time, right-click → Open, because it was downloaded).
   On Windows or Linux, run `python -m clinmatch.ui` after `pip install -e .`.
3. A page opens in your browser. Pick the task, choose your files, press **Run**. The result and every file it
   writes appear on the page, with download links.

The page runs only on your computer and needs the private link printed in the window; nothing is uploaded anywhere.
It is built from the command line, so it always offers exactly what the tool can do.

## Use it: a prescreening worksheet for one trial

```bash
python -m clinmatch.worksheet NCT01234567 --out worksheet.csv     # fetched from ClinicalTrials.gov
python -m clinmatch.worksheet criteria.txt --out worksheet.csv    # or pasted criteria
```

Splits the trial's eligibility text into criteria, classifies each with the study's rules and orders them for a
research coordinator: what can be answered from the record first, then what is partly checkable, then what only a
person can judge (consent, capacity, investigator opinion), each with an empty answer column. The header gives
that trial's ceiling, the share of its criteria a record could decide. It decides nothing; the investigator
confirms eligibility. Unlike matching systems such as TrialGPT, it does not rank patients; it makes the manual
check faster and shows where automation cannot help.

## Real-registry study: how much of trial eligibility can a prescreening agent check?
Try it: [Trial Criteria Checkability](https://huggingface.co/spaces/MHkhan50/trial-criteria-checkability) (paste any trial's criteria; runs in the browser). Data: [MHkhan50/clinicaltrials-eligibility-checkability](https://huggingface.co/datasets/MHkhan50/clinicaltrials-eligibility-checkability).

Before any agent screens patients, one number sets its ceiling: how many eligibility criteria can be decided from the
structured fields of an electronic health record at all. This study measures it on real protocols.

**Data.** ClinicalTrials.gov API v2 (US National Library of Medicine; public domain), retrieved 2026-12-11:
recruiting interventional trials for eight common conditions, up to 400 each, 2,822 trials after removing
duplicates, 49,563 criteria (median 15 per trial). Each bullet of the
inclusion or exclusion list is one criterion.

**Method.** Transparent rules (`src/clinmatch/ctgov.py`) put each criterion in one of 12 categories, checked in a
fixed order (consent and investigator judgement first). Categories are mapped to *structured* (age, sex, diagnosis,
medication, procedure, lab or vital threshold), *partly* (clinical scales, pregnancy, lifestyle, and criteria the rules
cannot place) or *needs a person* (consent, capacity, investigator judgement, study logistics).

| Condition | Criteria | Structured | Partly | Needs a person |
|---|---|---|---|---|
| breast cancer | 8,905 | 61% | 26% | 14% |
| type 2 diabetes | 6,754 | 57% | 30% | 12% |
| heart failure | 6,429 | 57% | 32% | 11% |
| chronic kidney disease | 5,877 | 55% | 32% | 12% |
| asthma | 3,666 | 54% | 32% | 14% |
| COPD | 4,570 | 50% | 38% | 12% |
| hypertension | 6,202 | 50% | 39% | 12% |
| major depressive disorder | 7,160 | 43% | 44% | 13% |
| **All** | 49,563 | **54%** | 34% | 12% |

![Checkability of eligibility criteria](results/ctgov/checkability.png)

1. **About half of the criteria can be checked from structured data** (54%), from
   43% in depression trials, where rating scales dominate,
   to 61% in breast cancer.
2. **Only 7% of trials (about 1 in 14) have inclusion criteria that are all
   structured.** For the rest, an agent can rule patients out but cannot confirm eligibility on its own; abstaining and
   handing over to a person is the expected outcome, not a failure.
3. **Inclusion lists need people more than exclusion lists** (17% vs
   9% of criteria), mostly for consent and capacity.
4. **Thresholds cluster on a few values**, which is what makes rule checks practical: HbA1c 6.5, 10, 7, 7.5 %;
   eGFR 30, 60, 15, 45 mL/min/1.73 m²; LVEF 50, 40, 35, 45 %; BMI 25, 30, 18, 18.5 kg/m².

**Limits.** The categories come from rules, not from annotators; 23% of criteria fall
outside every rule and are counted as *partly*. A random sample of 300 criteria with their rule label is in
`results/ctgov/criteria_sample_for_checking.csv` for manual checking (column `correct_category`); agreement will be
reported once it is labelled. "Structured" means a field normally exists in an EHR, not that it is recorded or
correct for a given patient.

Run: Kaggle notebook `notebooks/clinmatch_ctgov_cpu.ipynb` or `python src/clinmatch/ctgov.py` (internet needed).
Trial records used are in `results/ctgov/trials.jsonl.gz`.

## After enrolment: protocol deviation check

`clinmatch deviations` checks participant records against the protocol and links every finding to the clause it breaks:
consent before a study procedure, consent on an out-of-date version, a screening value outside a numeric inclusion range
(or inside an exclusion range), age outside the limits, a visit outside its window and a missed visit. Numeric criteria
are read from the protocol's own eligibility text; criteria that cannot be read into a number are listed for a person.

```bash
clinmatch deviations --eligibility examples/deviation/eligibility.txt --schedule examples/deviation/schedule.txt \
  --participants examples/deviation/participants.csv --min-age 18 --max-age 75 \
  --version 1.0=2026-10-01 --version 2.0=2027-01-01 --today 2027-05-01
```

On the synthetic example (5 participants) it finds 7 major deviations (one consent before procedure, one old consent
version, five eligibility breaches), 3 minor (one visit out of window, two missed visits) and 1 missing value to verify;
the participant with no planted problem gets none. Findings are proposals for the study team and monitor; nothing is
reported to a sponsor or ethics committee automatically.

## Components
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

## Safety and scope
All included profiles and protocols are fictional. This is not a medical device or clinical decision-support system. It does not assess real patient eligibility, recommend treatment, diagnose disease, access medical records, contact patients or enrol participants. No real-world clinical action may be based on its output. Qualified clinical research staff and trial sites must independently verify all criteria and decisions.

## Limitations

- **Real-registry study:** The categories come from rules, not from annotators; 23% of criteria fall outside every rule and are counted as *partly*. A random sample of 300 criteria with their rule label is in `results/ctgov/criteria_sample_for_checking.csv` for manual checking (column `correct_category`); agreement will be reported once it is labelled. "Structured" means a field normally exists in an EHR, not that it is recorded or correct for a given patient.
- **Prototype:** All included profiles and protocols are fictional; see Safety and scope.

## Datasets, models and demos

- Dataset (Kaggle): <https://www.kaggle.com/datasets/muzammalhussain11/clinicaltrials-eligibility-checkability>

## One reader with CarePath

```bash
pip install -e ../carepath-clinic-coordination
clinmatch match --carepath exports/csv --trials trials.csv
clinmatch match --carepath exports/fhir --carepath-format fhir --trials trials.csv
```

ClinMatch can read patients with [CarePath](https://github.com/MHKhan50/carepath-clinic-coordination)'s tested
readers, for EHR or Synthea CSV exports and HL7 FHIR R4 bundles. The clinic's care-gap list and the trial
pre-screening then see exactly the same record.
- **Conditions:** those active on the reference date.
- **Labs:** the latest value within two years, mapped from LOINC (HbA1c, eGFR, BMI, blood pressure, ALT,
  potassium, haemoglobin, LVEF).


## Use it as an MCP server

MCP (Model Context Protocol) is the open standard agents and AI apps use to find and call each other's tools.
`clinmatch-mcp` (or `python -m clinmatch.mcp_server`) starts clinmatch-agenticresearch as an MCP server over stdio, with no extra packages:
its commands become tools that MUAVİN, other agents, or any MCP client can call. Commands that serve, send, publish
or delete are not offered, so a person still takes those steps. A client configuration looks like:

```json
{"mcpServers": {"clinmatch": {"command": "clinmatch-mcp"}}}
```

## Authors

**Muzammal Hussain**

Software engineer, data scientist and AI researcher based in Glasgow, United Kingdom (ORCID: [0009-0001-2570-5686](https://orcid.org/0009-0001-2570-5686)).

## Eligibility in plain words

`clinmatch plain eligibility.txt [--model qwen2.5:7b]` writes each criterion in plain words next to the protocol
text. Symbols and abbreviations are always spelled out by rules. With a local Ollama model, a shorter rewrite is
used only when every number and every "not" or "without" is still there; otherwise the rules version stays and the
reason is shown.
