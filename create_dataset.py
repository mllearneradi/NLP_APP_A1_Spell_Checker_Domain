"""Authored held-out spelling cases; no patient data. Never used by engine."""
import json
from pathlib import Path
# input, expected spelling-only correction, category, valid domain terms, meaning anchors
health = [
("The patient developed tachycarda overnight.", "The patient developed tachycardia overnight.", "domain_typo", "patient", "tachycardia"),
("The CBC showed thrombocytopenia.", "The CBC showed thrombocytopenia.", "valid_abbreviation", "CBC thrombocytopenia", "thrombocytopenia"),
("No evidence of hypoglycema was found.", "No evidence of hypoglycemia was found.", "meaning_sensitive", "", "No hypoglycemia"),
("The creatinine level is elevaetd.", "The creatinine level is elevated.", "transposition", "creatinine", "creatinine elevated"),
("The ECG and echocardiogram results are stable.", "The ECG and echocardiogram results are stable.", "correct", "ECG echocardiogram", "stable"),
("The nurse recorded a BP of 120.", "The nurse recorded a BP of 120.", "clinical_structure", "BP", "BP 120"),
("The patinet have dyspnea.", "The patient have dyspnea.", "spelling_and_grammar", "dyspnea", "patient dyspnea"),
("The patient has dysphagia after surgery.", "The patient has dysphagia after surgery.", "similar_terms", "patient dysphagia", "dysphagia"),
("Review the bradycarda and arrhythma findings.", "Review the bradycardia and arrhythmia findings.", "multiple_errors", "", "bradycardia arrhythmia"),
("SpO2 was stable in the ICU.", "SpO2 was stable in the ICU.", "valid_abbreviation", "SpO2 ICU", "stable"),
("The biopys report is available.", "The biopsy report is available.", "transposition", "", "biopsy"),
("The radiologist noted hepatomegaly.", "The radiologist noted hepatomegaly.", "domain_preservation", "hepatomegaly", "hepatomegaly"),
("The patient denied epistaxis.", "The patient denied epistaxis.", "meaning_sensitive", "patient epistaxis", "denied epistaxis"),
("The ileum was examined.", "The ileum was examined.", "similar_terms", "ileum", "ileum"),
("The lead was positioned during the ECG.", "The lead was positioned during the ECG.", "cross_domain_word", "lead ECG", "lead"),
("The patient has sever chest pain.", "The patient has severe chest pain.", "real_word_context", "patient", "severe"),
("The patient recieved amoxicillin.", "The patient received amoxicillin.", "general_typo", "patient amoxicillin", "amoxicillin"),
("NPO pending bronchoscopy.", "NPO pending bronchoscopy.", "clinical_structure", "NPO bronchoscopy", "NPO bronchoscopy"),
("The hemoglogin result were reviewed.", "The hemoglobin result were reviewed.", "spelling_and_grammar", "", "hemoglobin"),
("The patient had dysphaga.", "The patient had dysphagia.", "ambiguous", "patient", "dysphagia"),
]
software = [
("The databse returns a JSON payload.", "The database returns a JSON payload.", "domain_typo", "JSON payload", "database"),
("The Kubernetes pod restarted.", "The Kubernetes pod restarted.", "correct", "Kubernetes pod", "Kubernetes pod"),
("The webhock event was received.", "The webhook event was received.", "domain_typo", "", "webhook"),
("The API are returning a respnse.", "The API are returning a response.", "spelling_and_grammar", "API", "response"),
("The nginx configuration uses an ingress.", "The nginx configuration uses an ingress.", "domain_preservation", "nginx ingress", "nginx ingress"),
("The token must not expire.", "The token must not expire.", "meaning_sensitive", "token", "not expire"),
("The Git commit was merged into the branch.", "The Git commit was merged into the branch.", "cross_domain_word", "Git commit branch", "commit branch"),
("The serializtion module processes JSON.", "The serialization module processes JSON.", "domain_typo", "JSON", "serialization"),
("Enable asyncronous callbacks.", "Enable asynchronous callbacks.", "domain_typo", "callbacks", "asynchronous"),
("The API endpoint uses OAuth.", "The API endpoint uses OAuth.", "valid_abbreviation", "API endpoint OAuth", "OAuth"),
("The mutex and semaphore guard access.", "The mutex and semaphore guard access.", "domain_preservation", "mutex semaphore", "mutex semaphore"),
("The systme rejected the requset.", "The system rejected the request.", "multiple_errors", "", "rejected request"),
("The middleware process the paylod.", "The middleware process the payload.", "spelling_and_grammar", "middleware", "payload"),
("The kubectl command returned no output.", "The kubectl command returned no output.", "meaning_sensitive", "kubectl", "no output"),
("The Redis cache stores keys.", "The Redis cache stores keys.", "correct", "Redis cache", "cache"),
("Restart pod after deployment.", "Restart pod after deployment.", "technical_structure", "pod deployment", "pod"),
("The port must be open for HTTPS.", "The port must be open for HTTPS.", "cross_domain_word", "port HTTPS", "port HTTPS"),
("The server uses a public key for authenication.", "The server uses a public key for authentication.", "domain_typo", "", "authentication"),
("The code should cache the date for the next query.", "The code should cache the data for the next query.", "real_word_context", "cache", "data"),
("The software uses deserializaton and bytecode.", "The software uses deserialization and bytecode.", "domain_typo", "bytecode", "deserialization"),
]
data=[]
for domain, rows in [("healthcare",health),("software",software)]:
    for i,(source,expected,category,terms,anchors) in enumerate(rows,1):
        data.append(dict(id=f"{domain[:2].upper()}{i:02}",domain=domain,category=category,original=source,expected_spelling=expected,valid_domain_terms=terms.split(),meaning_anchors=anchors.split()))
Path(__file__).with_name("heldout.json").write_text(json.dumps(data,indent=2)+"\n")
