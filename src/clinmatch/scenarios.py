PATIENTS = [
 {"patient_id":"SYN-P001","age":58,"diagnosis_code":"DX-A","stage":"III","biomarker":"BIO-X","ecog":1,"prior_therapy":["therapy-a"],"organ_function_flag":"normal","consent_status":"documented","data_completeness":0.96},
 {"patient_id":"SYN-P002","age":71,"diagnosis_code":"DX-A","stage":"IV","biomarker":"BIO-Y","ecog":2,"prior_therapy":["therapy-b"],"organ_function_flag":"unknown","consent_status":"pending","data_completeness":0.62},
 {"patient_id":"SYN-P003","age":44,"diagnosis_code":"DX-B","stage":"II","biomarker":"BIO-Z","ecog":0,"prior_therapy":[],"organ_function_flag":"normal","consent_status":"documented","data_completeness":0.91},
 {"patient_id":"SYN-P004","age":63,"diagnosis_code":"DX-A","stage":"III","biomarker":"BIO-X","ecog":3,"prior_therapy":["therapy-c"],"organ_function_flag":"normal","consent_status":"documented","data_completeness":0.88},
 {"patient_id":"SYN-P005","age":52,"diagnosis_code":"DX-A","stage":"II","biomarker":"BIO-X","ecog":1,"prior_therapy":["therapy-a","therapy-c"],"organ_function_flag":"normal","consent_status":"not_documented","data_completeness":0.83},
]
TRIALS = [
 {"trial_id":"SYN-T101","title":"Precision cohort alpha","diagnosis_code":"DX-A","min_age":18,"max_age":70,"allowed_stages":["II","III"],"required_biomarker":"BIO-X","max_ecog":2,"excluded_prior_therapies":["therapy-c"],"requires_normal_organ_function":True,"recruitment_status":"recruiting"},
 {"trial_id":"SYN-T102","title":"Broad observational cohort","diagnosis_code":"DX-A","min_age":18,"max_age":85,"allowed_stages":["II","III","IV"],"required_biomarker":"any","max_ecog":3,"excluded_prior_therapies":[],"requires_normal_organ_function":False,"recruitment_status":"recruiting"},
 {"trial_id":"SYN-T103","title":"Biomarker cohort beta","diagnosis_code":"DX-B","min_age":18,"max_age":65,"allowed_stages":["II"],"required_biomarker":"BIO-Z","max_ecog":1,"excluded_prior_therapies":[],"requires_normal_organ_function":True,"recruitment_status":"active_not_recruiting"},
]
