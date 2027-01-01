from .agents import (
    EligibilityAgent,
    EvidenceAgent,
    IntakeAgent,
    ProtocolParsingAgent,
    SafetyAndEquityAgent,
)
from .scenarios import PATIENTS, TRIALS


def run_pipeline(patients=None, trials=None):
    patients = PATIENTS if patients is None else patients
    trials = TRIALS if trials is None else trials
    p = IntakeAgent().run(patients)
    t = ProtocolParsingAgent().run(trials)
    matches = EligibilityAgent().run(p, t)
    evidenced = EvidenceAgent().run(matches, t)
    audited = SafetyAndEquityAgent().run(evidenced, p)
    return {"project":"ClinMatch-AgenticResearch","version":"0.1.0","synthetic_data_only":True,"clinical_decision_support":False,"human_review_required_for_every_candidate":True,"patients_processed":len(p),"trials_processed":len(t),"candidate_evaluations":len(audited),"evaluations":audited}
