import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from clinmatch import ctgov as C  # noqa: E402

TEXT = """Inclusion Criteria:

* Adults aged 18 to 75 years
* HbA1c between 7.0% and 10.5%
* Treated with metformin for at least 3 months
* Able to understand and sign informed consent

Exclusion Criteria:

* Pregnant or breastfeeding women
* eGFR < 30 mL/min/1.73m2
* Any condition that, in the opinion of the investigator, makes the participant unsuitable
* History of myocardial infarction within 6 months
"""


def test_split_and_classify():
    rows = C.split_criteria(TEXT)
    assert [s for s, _ in rows] == ["inclusion"] * 4 + ["exclusion"] * 4
    cats = [C.classify(c) for _, c in rows]
    assert cats == ["demographic", "lab_or_vital_threshold", "medication", "consent_or_capacity",
                    "pregnancy_contraception", "lab_or_vital_threshold", "investigator_judgement", "procedure_or_event"]


def test_analyse_and_thresholds():
    trials = [{"nct": "NCT1", "condition": "type 2 diabetes", "phase": "PHASE3", "criteria": TEXT}]
    res, sample = C.analyse(trials)
    assert res["n_criteria"] == 8 and res["share_trials_inclusion_fully_structured"] == 0.0
    assert res["lab_thresholds"]["HbA1c (%)"]["median"] == 7.0
    assert len(sample) == 8


def test_flatten_reads_api_shape():
    s = {"protocolSection": {"identificationModule": {"nctId": "NCT9"},
                             "eligibilityModule": {"eligibilityCriteria": TEXT, "minimumAge": "18 Years", "sex": "ALL"},
                             "designModule": {"phases": ["PHASE2"]}, "statusModule": {"startDateStruct": {"date": "2025-01"}}}}
    f = C.flatten(s, "x")
    assert f["nct"] == "NCT9" and f["phase"] == "PHASE2" and f["start"] == "2025-01"
