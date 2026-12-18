---
license: cc-by-4.0
pretty_name: ClinicalTrials.gov eligibility criteria, labelled by EHR checkability
language:
- en
tags:
- clinical-trials
- eligibility-criteria
- patient-prescreening
- electronic-health-records
- agents
size_categories:
- 10K<n<100K
task_categories:
- text-classification
configs:
- config_name: criteria
  data_files: criteria_labelled.csv.gz
- config_name: trials
  data_files: trials.jsonl.gz
- config_name: sample_for_checking
  data_files: criteria_sample_for_checking.csv
---

# ClinicalTrials.gov eligibility criteria, labelled by EHR checkability

49,563 inclusion and exclusion criteria from 2,822 recruiting interventional trials on ClinicalTrials.gov, each
placed in one of 12 categories and marked as checkable from **structured** EHR fields, **partly** checkable, or
needing **a person**. Built to answer one question before any prescreening agent is deployed: how much of a trial's
eligibility can be decided from structured patient data at all?

- Code and method: [github.com/MHKhan50/clinical-trial-prescreening-agents](https://github.com/MHKhan50/clinical-trial-prescreening-agents)
  (`src/clinmatch/ctgov.py`, `scripts/export_criteria.py`)
- Author: Muzammal Hussain, independent researcher, Glasgow ([ORCID 0009-0001-2570-5686](https://orcid.org/0009-0001-2570-5686))

## Source

ClinicalTrials.gov API v2 (US National Library of Medicine), retrieved 11 December 2026: recruiting interventional
trials for eight conditions (breast cancer, type 2 diabetes, heart failure, chronic kidney disease, asthma, COPD,
hypertension, major depressive disorder), up to 400 per condition, duplicates removed. The criteria text is as
registered by the trial sponsors; see the ClinicalTrials.gov terms and conditions. No patient data.

## Configs

| Config | Rows | Fields |
|---|---|---|
| `criteria` | 49,563 | `nct`, `condition`, `phase`, `section` (inclusion or exclusion), `order` (position in its trial's list), `category`, `checkable`, `text` |
| `trials` | 2,822 | `nct`, `condition`, `criteria` (full eligibility text), `min_age`, `max_age`, `sex`, `phase`, `start` |
| `sample_for_checking` | 300 | a random sample with the rule label and an empty `correct_category` column for manual checking |

Categories: `demographic`, `lab_or_vital_threshold`, `medication`, `diagnosis_or_history`, `procedure_or_event`
(structured); `pregnancy_contraception`, `clinical_score`, `substance_or_lifestyle`, `other` (partly);
`participation_logistics`, `consent_or_capacity`, `investigator_judgement` (needs a person).

## Main results

![Share of criteria checkable from structured EHR fields, by condition and category](checkability.png)

- 54% of criteria are structured, 34% partly and 12% need a person; from 43% structured in depression trials to 61%
  in breast cancer.
- Only 7% of trials have inclusion criteria that are all structured, so an agent can usually rule patients out but
  not confirm eligibility on its own.
- Inclusion lists need a person more often than exclusion lists (17% against 9% of criteria).

## Limitations

The labels come from transparent keyword rules, not from annotators; 23% of criteria match no rule and are counted as
`other` (partly). Agreement with manual labels has not been measured yet; the `sample_for_checking` config is for
that. "Structured" means that a field normally exists in an EHR, not that it is recorded or correct for a patient.

## Licence

Labels and derived files: CC BY 4.0. Criteria text: from ClinicalTrials.gov, subject to its terms.
