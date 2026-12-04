from dataclasses import asdict

class IntakeAgent:
    def run(self, patients):
        seen, out = set(), []
        for p in patients:
            if p["patient_id"] in seen:
                continue
            seen.add(p["patient_id"])
            if p["age"] >= 0 and p["ecog"] >= 0 and 0 <= p["data_completeness"] <= 1:
                out.append(dict(p))
        return out

class ProtocolParsingAgent:
    def run(self, trials):
        return [dict(t) for t in trials if t["recruitment_status"] in {"recruiting", "not_yet_recruiting", "active_not_recruiting"}]

class EligibilityAgent:
    def run(self, patients, trials):
        rows = []
        for p in patients:
            for t in trials:
                checks = {
                    "diagnosis": p["diagnosis_code"] == t["diagnosis_code"],
                    "age": t["min_age"] <= p["age"] <= t["max_age"],
                    "stage": p["stage"] in t["allowed_stages"],
                    "biomarker": t["required_biomarker"] == "any" or p["biomarker"] == t["required_biomarker"],
                    "performance_status": p["ecog"] <= t["max_ecog"],
                    "prior_therapy": not any(x in p["prior_therapy"] for x in t["excluded_prior_therapies"]),
                    "organ_function": (not t["requires_normal_organ_function"]) or p["organ_function_flag"] == "normal",
                }
                unknowns = []
                if p["organ_function_flag"] == "unknown" and t["requires_normal_organ_function"]:
                    unknowns.append("organ_function")
                if p["data_completeness"] < 0.75:
                    unknowns.append("incomplete_profile")
                failed = [k for k, v in checks.items() if not v]
                status = "HUMAN_REVIEW_REQUIRED" if unknowns else ("NOT_MATCHED_BY_SIMULATED_RULES" if failed else "POTENTIAL_MATCH_REQUIRES_SITE_CONFIRMATION")
                rows.append({"patient_id": p["patient_id"], "trial_id": t["trial_id"], "criteria_checks": checks, "failed_criteria": failed, "unknowns": unknowns, "prescreen_status": status, "data_completeness": p["data_completeness"]})
        return rows

class EvidenceAgent:
    def run(self, matches, trials):
        titles = {t["trial_id"]: t["title"] for t in trials}
        return [{**m, "protocol_reference": f"synthetic-protocol:{m['trial_id']}", "trial_title": titles[m["trial_id"]], "evidence_note": "Traceable to fictional protocol fields; not a clinical determination."} for m in matches]

class SafetyAndEquityAgent:
    def run(self, matches, patients):
        patient_by_id = {p["patient_id"]: p for p in patients}
        out = []
        for m in matches:
            flags = []
            if m["unknowns"]: flags.append("MISSING_OR_UNCERTAIN_DATA")
            if patient_by_id[m["patient_id"]]["consent_status"] != "documented": flags.append("CONSENT_NOT_CONFIRMED")
            if m["prescreen_status"] == "POTENTIAL_MATCH_REQUIRES_SITE_CONFIRMATION": flags.append("REQUIRES_TRIAL_SITE_VERIFICATION")
            out.append({**m, "safety_flags": flags, "human_review_required": True, "contact_or_enrolment_automated": False})
        return out
