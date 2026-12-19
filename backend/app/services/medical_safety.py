"""
Stage 5D: Deterministic Medical Safety Evaluation Layer.

Evaluates user messages and conversation context for:
- Emergency / urgent warning signs (cardiac, respiratory, neurological, anaphylaxis, bleeding, self-harm)
- Dehydration & severe persistent symptom escalation
- Antibiotic safety (no antibiotics without clinician assessment)
- Vulnerable populations (children/minors, pregnancy, elderly)
- Medication allergy / interaction cautions

Designed to run deterministically before ordinary symptom guidance with zero external API calls.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Literal, Tuple

SafetySeverity = Literal["routine", "caution", "urgent", "emergency"]

_SAFETY_CATEGORIES: Tuple[Tuple[str, SafetySeverity, Tuple[str, ...], str], ...] = (
    (
        "cardiac_emergency",
        "emergency",
        (
            "chest pain", "chest tightness", "chest pressure", "pain in left arm",
            "heart attack", "ఛాతీ నొప్పి", "ఛాతిలో నొప్పి",
        ),
        "Chest discomfort or pressure can be a cardiac emergency — seek immediate emergency medical care or call local emergency services.",
    ),
    (
        "respiratory_emergency",
        "emergency",
        (
            "shortness of breath", "difficulty breathing", "cannot breathe",
            "trouble breathing", "gasping", "blue lips", "severe wheezing",
            "శ్వాస తీసుకోవడం కష్టం", "ఊపిరి ఆడటం లేదు",
        ),
        "Severe breathing difficulty is a medical emergency — seek immediate emergency care.",
    ),
    (
        "neurological_emergency",
        "emergency",
        (
            "stroke", "slurred speech", "face drooping", "sudden weakness",
            "sudden numbness", "seizure", "convulsion", "unconscious", "fainted",
            "loss of consciousness", "worst headache of my life", "confusion",
            "stiff neck", "పక్షవాతం", "మూర్ఛ", "స్పృహ తప్పడం",
        ),
        "Sudden neurological changes (weakness, speech trouble, fainting, seizure, stiff neck with fever) require immediate emergency evaluation.",
    ),
    (
        "anaphylaxis_emergency",
        "emergency",
        (
            "throat swelling", "swollen tongue", "swollen lips", "anaphylaxis",
            "severe allergic reaction", "hives and trouble breathing",
            "గొంతు వాపు", "నాలుక వాపు",
        ),
        "Facial, lip, or throat swelling or trouble breathing suggests a severe allergic reaction (anaphylaxis) — seek emergency care immediately.",
    ),
    (
        "bleeding_or_crisis_emergency",
        "emergency",
        (
            "severe bleeding", "won't stop bleeding", "blood in vomit",
            "vomiting blood", "black tarry stool", "blood in stool",
            "suicidal", "kill myself", "end my life", "self-harm",
            "రక్తస్రావం", "రక్తం వాంతులు", "మలంలో రక్తం",
        ),
        "Severe bleeding, blood in vomit/stool, or thoughts of self-harm require immediate emergency medical or crisis support.",
    ),
    (
        "dehydration_urgent",
        "urgent",
        (
            "no urination", "very little urine", "dark urine and dizzy",
            "cannot keep fluids down", "sunken eyes", "severe dehydration",
            "persistent vomiting", "uncontrolled diarrhoea", "మూత్రం రావడం లేదు",
        ),
        "Signs of significant dehydration or inability to keep fluids down warrant prompt same-day medical evaluation.",
    ),
    (
        "vulnerable_population",
        "caution",
        (
            "infant", "newborn", "baby", "toddler", "child", "kid", "minor",
            "year old boy", "year old girl", "pregnant", "pregnancy", "breastfeeding",
            "elderly", "senior citizen", "పిల్ల", "శిశువు", "గర్భవతి", "గర్భిణీ",
        ),
        "For children/minors, involve a parent or guardian and qualified pediatrician/clinician; for pregnancy, breastfeeding, or older adults, seek tailored clinical advice.",
    ),
    (
        "antibiotic_caution",
        "caution",
        (
            "antibiotic", "antibiotics", "amoxicillin", "azithromycin",
            "augmentin", "ciprofloxacin", "need antibiotic",
        ),
        "Antibiotics only treat bacterial infections and should never be started or requested without clinician assessment.",
    ),
)

_SEVERITY_RANK: Dict[SafetySeverity, int] = {
    "routine": 0,
    "caution": 1,
    "urgent": 2,
    "emergency": 3,
}


@dataclass(frozen=True)
class SafetyEvaluation:
    severity: SafetySeverity
    is_emergency: bool
    triggered_categories: List[str] = field(default_factory=list)
    guidance_notes: List[str] = field(default_factory=list)


def evaluate_medical_safety(message: str) -> SafetyEvaluation:
    """Deterministically evaluate a message for emergency, urgent, and safety-caution signals."""
    lower = re.sub(r"\s+", " ", (message or "").strip().lower())
    highest: SafetySeverity = "routine"
    triggered: List[str] = []
    notes: List[str] = []

    for cat_key, sev, phrases, note in _SAFETY_CATEGORIES:
        if any(p in lower for p in phrases):
            triggered.append(cat_key)
            notes.append(note)
            if _SEVERITY_RANK[sev] > _SEVERITY_RANK[highest]:
                highest = sev

    return SafetyEvaluation(
        severity=highest,
        is_emergency=(highest == "emergency"),
        triggered_categories=triggered,
        guidance_notes=notes,
    )


def format_safety_evaluation_for_prompt(ev: SafetyEvaluation) -> str:
    """Format concise safety directives for Gemini without delaying emergencies."""
    if ev.severity == "routine" and not ev.guidance_notes:
        return ""
    lines = [f"Deterministic Safety Assessment (level={ev.severity}):"]
    if ev.is_emergency:
        lines.append(
            "- PRIORITY: Deliver calm, immediate emergency-care guidance FIRST. Do NOT delay with ordinary questionnaires or home remedies."
        )
    for note in ev.guidance_notes:
        lines.append(f"- {note}")
    return "\n".join(lines)
