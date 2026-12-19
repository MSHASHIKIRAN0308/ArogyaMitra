"""
Universal Medical Intent Classifier & Diagnostic Report Panel Detector.

Lightweight, deterministic routing layer that distinguishes:
- Common symptom questions
- Chronic disease education
- Complex disease education
- Medical report interpretation (HbA1c/Diabetes, CBC, Lipid, Thyroid, KFT, LFT, ECG)
- Prescription explanation
- Medicine information & safety
- Preventive health
- Follow-up questions
- General health questions

Works across English, Telugu script (తెలుగు), and Teluglish without calling
an extra LLM round-trip.
"""

from __future__ import annotations

import re
from typing import Dict, List, Literal, Tuple

from app.schemas.documents import DocumentRecord
from app.services.symptom_analyzer import analyze_symptom_context, normalize_medical_text

MedicalIntent = Literal[
    "emergency",
    "symptom_guidance",
    "chronic_disease",
    "complex_disease",
    "report_interpretation",
    "prescription_explanation",
    "medicine_info",
    "medicine_safety",
    "preventive_health",
    "follow_up",
    "general_health",
]

ReportPanelType = Literal[
    "diabetes_hba1c",
    "cbc",
    "lipid_profile",
    "thyroid_profile",
    "kidney_function",
    "liver_function",
    "ecg",
    "general_diagnostic",
]

# --- Intent keyword sets (English + Telugu + Teluglish) ---

_PRESCRIPTION_KEYWORDS = (
    "prescription",
    "rx",
    "handwritten",
    "doctor wrote",
    "my tablets",
    "these tablets",
    "these medicines",
    "ee tablet",
    "ee matra",
    "ee mandu",
    "matralu",
    "mandulu",
    "goli",
    "golilu",
    "ప్రిస్క్రిప్షన్",
    "మందులు",
    "టాబ్లెట్",
    "మాత్రలు",
)

_MEDICINE_SAFETY_KEYWORDS = (
    "side effect",
    "side effects",
    "interaction",
    "interactions",
    "safe to take",
    "together with",
    "overdose",
    "allergic to",
    "during pregnancy",
    "breastfeeding",
    "child",
    "kid",
    "baby",
    "infant",
    "minor",
    "పిల్లలకు",
    "గర్భధారణ",
    "దుష్ప్రభావాలు",
    "సైడ్ ఎఫెక్ట్",
    "పిల్ల",
)

_MEDICINE_INFO_KEYWORDS = (
    "tablet",
    "tablets",
    "medicine",
    "medicines",
    "capsule",
    "capsules",
    "syrup",
    "antibiotic",
    "paracetamol",
    "metformin",
    "ibuprofen",
    "pantoprazole",
    "cetirizine",
    "azithromycin",
    "levothyroxine",
    "statin",
    "insulin",
    "inhaler",
    "dose",
    "dosage",
    "used for",
    "enduku use",
    "deniki",
    "మందు",
    "మోతాదు",
    "ఎందుకు వాడతారు",
)

_REPORT_KEYWORDS = (
    "report",
    "lab",
    "blood test",
    "test result",
    "hba1c",
    "a1c",
    "cbc",
    "hemoglobin",
    "haemoglobin",
    "platelet",
    "wbc",
    "rbc",
    "cholesterol report",
    "cholesterol test",
    "lipid profile",
    "lipid panel",
    "ldl",
    "hdl",
    "triglyceride",
    "thyroid report",
    "thyroid profile",
    "thyroid test",
    "tsh",
    "t3",
    "t4",
    "creatinine",
    "egfr",
    "urea",
    "sgot",
    "sgpt",
    "ast",
    "alt",
    "bilirubin",
    "liver function",
    "kidney function",
    "lft",
    "kft",
    "rft",
    "ecg",
    "ekg",
    "qrs",
    "qtc",
    "pr interval",
    "st segment",
    "sinus rhythm",
    "reference range",
    "fasting sugar",
    "ppbs",
    "rbs",
    "fbs",
    "రిపోర్ట్",
    "నివేదిక",
    "పరీక్ష",
    "రక్త పరీక్ష",
    "ఈసీజీ",
)

_SYMPTOM_KEYWORDS = (
    "fever",
    "headache",
    "cold",
    "cough",
    "sore throat",
    "throat pain",
    "stomach pain",
    "abdominal pain",
    "acidity",
    "gas",
    "indigestion",
    "vomit",
    "vomiting",
    "diarrhea",
    "diarrhoea",
    "loose motion",
    "allergy",
    "allergies",
    "rash",
    "itching",
    "skin",
    "body pain",
    "body ache",
    "fatigue",
    "weakness",
    "dizziness",
    "difficulty sleeping",
    "insomnia",
    "trouble sleeping",
    "poor sleep",
    "chest pain",
    "shortness of breath",
    "నిద్ర పట్టడం లేదు",
    "నిద్రలేమి",
    "jwaram",
    "thala noppi",
    "daggu",
    "jalubu",
    "kadupu noppi",
    "vantulu",
    "virochana",
    "ollu noppi",
    "జ్వరం",
    "తలనొప్పి",
    "దగ్గు",
    "జలుబు",
    "గొంతు నొప్పి",
    "కడుపు నొప్పి",
    "వాంతులు",
    "విరేచనాలు",
    "దురద",
    "ఒళ్లు నొప్పి",
)

_CHRONIC_KEYWORDS = (
    "diabetes",
    "type 1",
    "type 2",
    "sugar",
    "hypertension",
    "high bp",
    "blood pressure",
    "thyroid",
    "hypothyroid",
    "hyperthyroid",
    "asthma",
    "kidney disease",
    "ckd",
    "fatty liver",
    "liver disease",
    "cirrhosis",
    "cardiovascular",
    "heart disease",
    "coronary",
    "high cholesterol",
    "dyslipidemia",
    "copd",
    "మధుమేహం",
    "షుగర్",
    "బీపీ",
    "రక్తపోటు",
    "థైరాయిడ్",
    "ఆస్తమా",
    "మూత్రపిండ",
    "కాలేయ",
    "గుండె జబ్బు",
    "కొలెస్ట్రాల్",
)

_COMPLEX_KEYWORDS = (
    "neurolog",
    "stroke",
    "epilepsy",
    "seizure",
    "migraine",
    "parkinson",
    "alzheimer",
    "neuropathy",
    "autoimmune",
    "lupus",
    "rheumatoid",
    "psoriasis",
    "multiple sclerosis",
    "infectious",
    "tuberculosis",
    "tb",
    "dengue",
    "malaria",
    "typhoid",
    "hepatitis",
    "hiv",
    "anemia",
    "anaemia",
    "leukemia",
    "lymphoma",
    "thalassemia",
    "hemophilia",
    "blood disorder",
    "pneumonia",
    "bronchitis",
    "ibs",
    "ibd",
    "ulcer",
    "pancreatitis",
    "gallstone",
    "cancer",
    "tumor",
    "tumour",
    "carcinoma",
    "biopsy",
    "chemo",
    "arthritis",
    "osteoporosis",
    "fracture",
    "bone",
    "joint",
    "క్యాన్సర్",
    "డెంగ్యూ",
    "మలేరియా",
    "క్షయ",
    "పక్షవాతం",
    "మూర్ఛ",
    "కీళ్ల నొప్పులు",
    "రక్తహీనత",
)

_PREVENTIVE_KEYWORDS = (
    "prevent",
    "prevention",
    "diet",
    "exercise",
    "vaccine",
    "vaccination",
    "screening",
    "healthy lifestyle",
    "weight loss",
    "sleep",
    "stress",
    "hydration",
    "immunity",
    "నివారణ",
    "ఆహారం",
    "వ్యాయామం",
    "టీకా",
)


def is_prescription_query(text: str) -> bool:
    """Return True only when the user is specifically asking about a prescription or medicines."""
    lower = (text or "").lower()
    if any(kw in lower for kw in _PRESCRIPTION_KEYWORDS):
        return True
    # Avoid treating pure lab/ECG/report questions as prescription extraction
    if any(kw in lower for kw in _REPORT_KEYWORDS) and not any(
        kw in lower for kw in ("tablet", "tablets", "medicine", "medicines", "matra", "mandulu", "మందు", "టాబ్లెట్")
    ):
        return False
    # Follow-up phrases asking about already-extracted prescription medicines
    if any(
        phrase in lower
        for phrase in (
            "what are their uses",
            "what is it used for",
            "what are these used for",
            "side effects",
            "why did the doctor prescribe",
            "explain each",
            "explain all",
            "prathi tablet",
            "gurinchi cheppu",
            "enduku use",
        )
    ) and not any(kw in lower for kw in ("hba1c", "cbc", "lipid", "thyroid", "ecg", "creatinine", "bilirubin")):
        return True
    return any(kw in lower for kw in _MEDICINE_INFO_KEYWORDS)


def classify_medical_intent(
    message: str,
    has_history: bool = False,
    has_document: bool = False,
) -> MedicalIntent:
    """Classify the primary healthcare intent of the user's latest message."""
    raw = (message or "").strip()
    lower = normalize_medical_text(raw)
    words = re.findall(r"[a-z0-9\u0C00-\u0C7F]+", lower)

    sym_ctx = analyze_symptom_context(raw)
    if sym_ctx.is_emergency:
        return "emergency"

    if has_document:
        if any(kw in lower for kw in _PRESCRIPTION_KEYWORDS):
            return "prescription_explanation"
        if any(kw in lower for kw in _REPORT_KEYWORDS):
            return "report_interpretation"

    if any(kw in lower for kw in _PRESCRIPTION_KEYWORDS):
        return "prescription_explanation"

    if any(kw in lower for kw in _MEDICINE_SAFETY_KEYWORDS) and any(
        kw in lower for kw in _MEDICINE_INFO_KEYWORDS + _PRESCRIPTION_KEYWORDS + ("drug", "pill", "medication")
    ):
        return "medicine_safety"

    if any(
        (re.search(rf"\b{re.escape(kw)}\b", lower) if kw.isascii() and len(kw) <= 4 else kw in lower)
        for kw in _REPORT_KEYWORDS
    ):
        return "report_interpretation"

    if any(kw in lower for kw in _MEDICINE_INFO_KEYWORDS):
        return "medicine_info"

    if any(kw in lower for kw in _COMPLEX_KEYWORDS):
        return "complex_disease"

    if any(kw in lower for kw in _CHRONIC_KEYWORDS):
        return "chronic_disease"

    if any(kw in lower for kw in _SYMPTOM_KEYWORDS):
        return "symptom_guidance"

    if any(kw in lower for kw in _PREVENTIVE_KEYWORDS):
        return "preventive_health"

    if has_history and len(words) <= 10:
        return "follow_up"

    return "general_health"


def build_intent_guidance(intent: MedicalIntent) -> str:
    """Return concise, tailored response-structure guidance for the detected intent."""
    if intent == "emergency":
        return (
            "Task Focus — Potential Medical Emergency:\n"
            "- Calmly and clearly advise seeking IMMEDIATE emergency medical care or calling local emergency services right away.\n"
            "- Do not delay urgent care with lengthy questionnaires or home-remedy suggestions."
        )
    if intent == "symptom_guidance":
        return (
            "Task Focus — Symptom Understanding & Guidance:\n"
            "- Address the SPECIFIC symptom described in plain, empathetic language — never use a generic one-size-fits-all template.\n"
            "- Explain likely common causes and clearly communicate uncertainty (do NOT claim a confirmed diagnosis).\n"
            "- Focus first on practical non-medication comfort/safety measures (e.g., rest, hydration, monitoring) and clear warning signs.\n"
            "- Do NOT automatically recommend paracetamol, acetaminophen, ibuprofen, or any medication unless the user specifically asks about a medicine or it is clearly contextually appropriate; never give individualized prescriptions or pediatric doses (involve a parent/guardian and clinician for minors).\n"
            "- Ask only 1–2 high-value follow-up questions tailored to this exact symptom (e.g., duration, severity, key associated symptoms)."
        )
    if intent == "chronic_disease":
        return (
            "Task Focus — Chronic Disease Education:\n"
            "- Cover relevant aspects clearly: symptoms, common causes/risk factors, typical investigations/tests, standard medical treatment approaches (high-level, not individualized prescribing), potential complications, ongoing monitoring, and practical lifestyle measures.\n"
            "- Encourage regular follow-up with a qualified clinician."
        )
    if intent == "complex_disease":
        return (
            "Task Focus — Complex Disease Education:\n"
            "- Provide accurate, structured, empathetic educational explanations (overview, common signs, how clinicians investigate/evaluate it, general management categories, and key questions to ask).\n"
            "- Never pretend to diagnose. Recommend the appropriate medical specialist (e.g., neurologist, rheumatologist, hematologist, pulmonologist, gastroenterologist, oncologist, orthopedist) for evaluation."
        )
    if intent == "report_interpretation":
        return (
            "Task Focus — Medical Report / Lab Interpretation:\n"
            "- Explain what the test(s) measure, the exact values/units/reference ranges if provided, and what high/low/normal patterns can generally indicate.\n"
            "- Highlight relationships between related parameters (e.g., HbA1c with fasting/PP glucose, LDL/HDL/triglycerides, TSH with T3/T4, creatinine/eGFR/urea, AST/ALT/bilirubin, CBC indices, or ECG intervals/rhythm).\n"
            "- Never invent missing values, units, or reference ranges, and never make a definitive diagnosis from lab values alone."
        )
    if intent == "prescription_explanation":
        return (
            "Task Focus — Prescription Explanation:\n"
            "- Explain each clearly identified medicine's general purpose, class, precautions, and the written instructions separately.\n"
            "- Flag unclear or unreadable names/dosages for verification with the prescribing doctor or pharmacist. Never guess handwriting or modify doses."
        )
    if intent == "medicine_info":
        return (
            "Task Focus — Medicine Information:\n"
            "- Explain the medicine's general class, approved/common uses, important precautions, common side effects, and when to seek medical advice.\n"
            "- Do not prescribe, recommend starting/stopping treatment, or give individualized dosages. For children/minors, advise consulting a parent/guardian and healthcare professional."
        )
    if intent == "medicine_safety":
        return (
            "Task Focus — Medicine Safety:\n"
            "- Highlight known precautions, potential interaction categories, allergy/pregnancy/organ-function considerations, and safe verification steps.\n"
            "- Avoid false reassurance when complete medication history is unavailable. Always involve a clinician/pharmacist, and a parent/guardian for minors."
        )
    if intent == "preventive_health":
        return (
            "Task Focus — Preventive Health:\n"
            "- Share practical, evidence-informed prevention, nutrition, physical activity, screening, vaccination, and lifestyle guidance suited to everyday life."
        )
    if intent == "follow_up":
        return (
            "Task Focus — Conversational Follow-up:\n"
            "- Use the prior conversation context directly to answer the follow-up concisely and naturally while matching the latest message's language."
        )
    return (
        "Task Focus — General Health Education:\n"
        "- Give a clear, direct, empathetic, and practical explanation tailored to the user's question."
    )


# --- Diagnostic Report Panel Detection ---

_PANEL_SIGNATURES: Dict[ReportPanelType, Tuple[str, ...]] = {
    "diabetes_hba1c": ("hba1c", "a1c", "fasting glucose", "fasting blood", "fbs", "ppbs", "post prandial", "rbs", "glucose", "insulin"),
    "cbc": ("hemoglobin", "haemoglobin", "wbc", "total leukocyte", "rbc", "platelet", "hematocrit", "haematocrit", "pcv", "mcv", "mch", "mchc", "cbc", "complete blood"),
    "lipid_profile": ("lipid", "total cholesterol", "cholesterol", "ldl", "hdl", "vldl", "triglyceride", "triglycerides"),
    "thyroid_profile": ("thyroid", "tsh", "free t3", "free t4", "total t3", "total t4", "ft3", "ft4", "t3", "t4"),
    "kidney_function": ("creatinine", "egfr", "blood urea", "urea", "bun", "uric acid", "sodium", "potassium", "kidney", "renal", "kft", "rft"),
    "liver_function": ("sgot", "sgpt", "ast", "alt", "alp", "alkaline phosphatase", "bilirubin", "albumin", "total protein", "ggt", "liver", "lft"),
    "ecg": ("ecg", "ekg", "electrocardiogram", "sinus rhythm", "pr interval", "qrs", "qtc", "qt interval", "st segment", "t wave", "heart rate", "axis"),
}

_PANEL_RELATIONSHIP_NOTES: Dict[ReportPanelType, str] = {
    "diabetes_hba1c": (
        "Compare HbA1c (2–3 month average glucose) alongside fasting (FBS), post-meal (PPBS), or random glucose (RBS) if present; "
        "explain discrepancies (e.g., normal FBS with elevated HbA1c or vice versa) and review patterns without diagnosing."
    ),
    "cbc": (
        "Review RBC/hemoglobin/PCV/MCV/MCH together for oxygen-carrying & anemia patterns, WBC/differential for immune/infection signals, "
        "and platelets for clotting status."
    ),
    "lipid_profile": (
        "Evaluate LDL, HDL, triglycerides, and total cholesterol together (and TC/HDL ratio if stated) rather than in isolation; "
        "explain cardiovascular risk context carefully."
    ),
    "thyroid_profile": (
        "Interpret TSH together with Free/Total T4 and T3 (e.g., high TSH with low T4 vs normal T4 subclinical pattern)."
    ),
    "kidney_function": (
        "Review serum creatinine alongside eGFR, urea/BUN, and electrolytes (sodium/potassium) as a combined kidney filtration picture."
    ),
    "liver_function": (
        "Review liver enzymes (AST/SGOT, ALT/SGPT, ALP, GGT) alongside bilirubin and albumin/total protein to distinguish enzyme vs synthetic/bile-flow patterns."
    ),
    "ecg": (
        "Explain any stated rhythm, heart rate, PR/QRS/QTc intervals, ST-T wave observations, and printed machine interpretation clearly. "
        "Always note that ECG tracings require a qualified doctor's clinical reading, especially if chest pain, dizziness, fainting, or breathlessness occur."
    ),
    "general_diagnostic": (
        "Explain each extracted parameter clearly using exact values, units, and reference ranges, noting relationships where applicable."
    ),
}


def detect_report_panels(doc: DocumentRecord) -> Tuple[List[ReportPanelType], List[str]]:
    """Detect which diagnostic report panels appear in an uploaded DocumentRecord."""
    corpus_parts: List[str] = [doc.file_name or ""]
    for p in doc.pages:
        if p.text:
            corpus_parts.append(p.text[:4000])
    for t in doc.structured_data.test_results:
        corpus_parts.append(t.test_name or "")
    corpus = " ".join(corpus_parts).lower()

    matched: List[ReportPanelType] = []
    for panel, tokens in _PANEL_SIGNATURES.items():
        if any(tok in corpus for tok in tokens):
            matched.append(panel)

    if not matched:
        matched.append("general_diagnostic")

    notes = [_PANEL_RELATIONSHIP_NOTES[p] for p in matched]
    return matched, notes
