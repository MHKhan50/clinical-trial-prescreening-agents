from clinmatch.agents import IntakeAgent
from clinmatch.pipeline import run_pipeline
from clinmatch.scenarios import PATIENTS


def test_pipeline_counts():
 r=run_pipeline(); assert (r["patients_processed"],r["trials_processed"],r["candidate_evaluations"])==(5,3,15)
def test_every_candidate_requires_human_review():
 r=run_pipeline(); assert all(x["human_review_required"] and not x["contact_or_enrolment_automated"] for x in r["evaluations"])
def test_uncertainty_escalated():
 r=run_pipeline(); p2=[x for x in r["evaluations"] if x["patient_id"]=="SYN-P002"]; assert any(x["prescreen_status"]=="HUMAN_REVIEW_REQUIRED" for x in p2)
def test_consent_flag_visible():
 r=run_pipeline(); p5=[x for x in r["evaluations"] if x["patient_id"]=="SYN-P005"]; assert any("CONSENT_NOT_CONFIRMED" in x["safety_flags"] for x in p5)
def test_deduplicates_patient_ids():
 assert len(IntakeAgent().run([PATIENTS[0],PATIENTS[0]]))==1
def test_evidence_trace_present():
 assert all(x["protocol_reference"].startswith("synthetic-protocol:") for x in run_pipeline()["evaluations"])
