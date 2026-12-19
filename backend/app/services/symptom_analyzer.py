"""
Stage 5B.1: Universal Symptom Understanding & Misspelling Normalization Layer.

Extracts structured context from natural-language symptom descriptions
(English, Telugu script, Teluglish, and common misspellings) without hardcoded
canned answers:
- Primary symptom category & matched terms
- Emergency / red-flag detection
- Duration & severity signals (when mentioned)
- Associated symptoms & user-mentioned medicines
- Useful, focused follow-up prompts (1–2 targeted questions, never a questionnaire)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from app.schemas.chat import ChatHistoryItem
from app.services.medical_safety import evaluate_medical_safety

# Lightweight misspelling / variant normalization map (non-destructive; original text preserved)
_SPELLING_NORMALIZATION: Dict[str, str] = {
    "headche": "headache",
    "headahe": "headache",
    "hedache": "headache",
    "fevr": "fever",
    "feever": "fever",
    "fiver": "fever",
    "vomitting": "vomiting",
    "vommiting": "vomiting",
    "vomting": "vomiting",
    "diarhea": "diarrhoea",
    "diarrhea": "diarrhoea",
    "diahrea": "diarrhoea",
    "loose motons": "loose motions",
    "loos motion": "loose motions",
    "stomch": "stomach",
    "stomachache": "stomach pain",
    "coughh": "cough",
    "cof": "cough",
    "cgh": "cough",
    "sleeples": "difficulty sleeping",
    "insomniaa": "insomnia",
    "sleeplessness": "difficulty sleeping",
    "cant sleep": "difficulty sleeping",
    "cannot sleep": "difficulty sleeping",
    "bodypain": "body pain",
    "bodyache": "body pain",
    "acidityy": "acidity",
    "thyriod": "thyroid",
    "diabetis": "diabetes",
    "diabtes": "diabetes",
    "sugarrr": "sugar",
    "bp": "blood pressure",
    "jwaram": "fever",
    "thala noppi": "headache",
    "tala noppi": "headache",
    "ollu noppi": "body pain",
    "kadupu noppi": "stomach pain",
    "vantulu": "vomiting",
    "virochana": "diarrhoea",
    "virochanaalu": "diarrhoea",
    "daggu": "cough",
    "jalubu": "cold",
    "nidra pattadam ledu": "difficulty sleeping",
}

_EMERGENCY_PATTERNS: Tuple[str, ...] = (
    "chest pain",
    "chest tightness",
    "cannot breathe",
    "shortness of breath",
    "difficulty breathing",
    "severe bleeding",
    "unconscious",
    "fainted",
    "stroke",
    "slurred speech",
    "sudden weakness",
    "suicidal",
    "kill myself",
    "seizure",
    "severe allergic",
    "throat swelling",
    "blood in vomit",
    "blood in stool",
    "ఛాతీ నొప్పి",
    "శ్వాస తీసుకోవడం కష్టం",
    "రక్తస్రావం",
    "మూర్ఛ",
)

# Symptom domains with associated terms & concise clinical focus cues (guidance, NOT templates)
_SYMPTOM_SPECS: List[Tuple[str, Tuple[str, ...], str, str]] = [
    (
        "headache",
        ("headache", "migraine", "head pain", "head hurts", "thala noppi", "తలనొప్పి"),
        "headache (tension, dehydration, screen strain, sinus, migraine, or secondary causes)",
        "Ask briefly about duration, location/type (throbbing vs dull), and red flags (fever, stiff neck, vision changes, sudden 'thunderclap' onset).",
    ),
    (
        "fever",
        ("fever", "temperature", "chills", "jwaram", "జ్వరం"),
        "fever (viral vs bacterial infection, hydration, temperature monitoring, rest)",
        "Ask briefly how long it has lasted, highest measured temperature, and any accompanying symptoms (rash, cough, burning urination).",
    ),
    (
        "body_pain",
        ("body pain", "body ache", "muscle pain", "joint ache", "myalgia", "fatigue", "weakness", "weak", "tired", "ollu noppi", "ఒళ్లు నొప్పి", "నీరసం"),
        "body pain / fatigue (viral illness, muscle strain, poor sleep, dehydration, nutrient deficiency, or underlying inflammatory/thyroid causes)",
        "Ask briefly whether it came on suddenly or gradually, if fever is present, and whether it affects rest or specific joints.",
    ),
    (
        "vomiting",
        ("vomit", "vomiting", "nausea", "throwing up", "vantulu", "వాంతులు", "వికారం"),
        "nausea/vomiting (gastroenteritis, food-borne illness, acidity, motion/migraine, or pregnancy/medication effects)",
        "Ask briefly how many episodes have occurred, whether fluids stay down, and watch for dehydration signs or blood/severe pain.",
    ),
    (
        "diarrhoea",
        ("diarrhoea", "loose motion", "loose motions", "watery stool", "virochana", "విరేచనాలు"),
        "diarrhoea / loose motions (viral/bacterial/food-related gut irritation, oral rehydration & electrolyte focus, food hygiene)",
        "Ask briefly about duration, stool frequency, ability to drink fluids, and warning signs (blood/mucus in stool, high fever, low urine output).",
    ),
    (
        "stomach_pain",
        ("stomach pain", "stomach ache", "abdominal pain", "belly pain", "acidity", "heartburn", "gas", "indigestion", "bloating", "kadupu noppi", "కడుపు నొప్పి", "గ్యాస్"),
        "digestive / abdominal complaint (gastritis/acidity, indigestion, constipation, trapped gas, food trigger, or gallbladder/ulcer/appendicitis possibilities)",
        "Ask briefly where the pain is located (upper vs lower right), relation to meals, and red flags (severe persistent pain, fever, persistent vomiting).",
    ),
    (
        "cough_cold",
        ("cough", "cold", "sore throat", "runny nose", "congestion", "sneezing", "throat pain", "daggu", "jalubu", "దగ్గు", "జలుబు", "గొంతు నొప్పి"),
        "cough / cold / sore throat (viral upper respiratory infection, allergy, irritation/reflux, asthma, or bacterial causes if prolonged)",
        "Ask briefly whether the cough is dry or with phlegm, how long it has lasted, and check for shortness of breath, wheezing, or high fever.",
    ),
    (
        "sleep_difficulty",
        ("difficulty sleeping", "insomnia", "trouble sleeping", "poor sleep", "sleep problem", "awake at night", "నిద్ర పట్టడం లేదు", "నిద్రలేమి"),
        "sleep difficulty / insomnia (stress, caffeine/screen habits, irregular schedule, pain, sleep apnea, or thyroid/anxiety contributors)",
        "Ask briefly how long sleep has been disrupted, trouble falling vs staying asleep, and daytime sleepiness or snoring.",
    ),
    (
        "skin_allergy",
        ("rash", "itching", "allergy", "allergic", "hives", "skin", "eczema", "acne", "fungal", "దురద", "చర్మం", "దద్దుర్లు"),
        "skin / allergy concern (contact irritation, urticaria/allergy, eczema, fungal/bacterial infection, or drug reaction)",
        "Ask briefly where it appears, any new soaps/foods/medicines, and check for urgent swelling of lips/tongue or breathing difficulty.",
    ),
]

_DURATION_RE = re.compile(
    r"\b(\d+\s*(?:hour|hours|hr|hrs|day|days|week|weeks|month|months)|since\s+(?:morning|yesterday|last night|two days|a week)|today|tonight)\b",
    re.IGNORECASE,
)

_SEVERITY_RE = re.compile(
    r"\b(mild|moderate|severe|very bad|intense|unbearable|high|low-grade|slight|worst)\b",
    re.IGNORECASE,
)

_MENTIONED_MED_RE = re.compile(
    r"\b(paracetamol|dolo|crocin|ibuprofen|aspirin|combiflam|pantoprazole|pan-d|omez|metformin|cetirizine|allegra|azithromycin|augmentin|ors|electral)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class SymptomContext:
    normalized_text: str
    is_emergency: bool
    primary_symptom: Optional[str] = None
    associated_symptoms: List[str] = field(default_factory=list)
    duration: Optional[str] = None
    severity: Optional[str] = None
    mentioned_medicines: List[str] = field(default_factory=list)
    focus_note: str = ""
    followup_hint: str = ""


def normalize_medical_text(text: str) -> str:
    """Apply conservative misspelling normalization without changing original meaning."""
    out = re.sub(r"\s+", " ", (text or "").strip().lower())
    for wrong, right in _SPELLING_NORMALIZATION.items():
        if " " in wrong:
            out = out.replace(wrong, right)
        else:
            out = re.sub(rf"\b{re.escape(wrong)}\b", right, out)
    return out


def analyze_symptom_context(message: str) -> SymptomContext:
    """Extract structured symptom signals from a user message."""
    norm = normalize_medical_text(message)
    safety_ev = evaluate_medical_safety(norm)
    is_emergency = safety_ev.is_emergency or any(pat in norm for pat in _EMERGENCY_PATTERNS)

    matched_specs: List[Tuple[str, str, str]] = []
    for sym_key, triggers, focus_note, followup_hint in _SYMPTOM_SPECS:
        if any(t in norm for t in triggers):
            matched_specs.append((sym_key, focus_note, followup_hint))

    primary = matched_specs[0][0] if matched_specs else None
    associated = [s[0] for s in matched_specs[1:]]
    focus_note = matched_specs[0][1] if matched_specs else ""
    followup_hint = matched_specs[0][2] if matched_specs else ""

    dur_match = _DURATION_RE.search(norm)
    sev_match = _SEVERITY_RE.search(norm)
    meds = list(dict.fromkeys(m.group(1).title() for m in _MENTIONED_MED_RE.finditer(norm)))

    return SymptomContext(
        normalized_text=norm,
        is_emergency=is_emergency,
        primary_symptom=primary,
        associated_symptoms=associated,
        duration=dur_match.group(1) if dur_match else None,
        severity=sev_match.group(1).lower() if sev_match else None,
        mentioned_medicines=meds,
        focus_note=focus_note,
        followup_hint=followup_hint,
    )


def analyze_conversation_symptom_context(
    message: str,
    history: Optional[List[ChatHistoryItem]] = None,
) -> SymptomContext:
    """
    Stage 5D: Multi-symptom & multi-turn context aggregator.

    Merges symptoms, duration, severity, and mentioned medicines across prior user turns
    in the active conversation so follow-ups preserve all mentioned symptoms and avoid
    re-asking already answered questions.
    """
    curr = analyze_symptom_context(message)
    prior_user_msgs = [
        h.content for h in (history or []) if h.role == "user" and h.content and h.content.strip()
    ][-6:]
    if not prior_user_msgs:
        return curr

    all_symptoms: List[str] = []
    seen_sym: set[str] = set()
    durations: List[str] = []
    severities: List[str] = []
    meds: List[str] = []
    focus_notes: List[str] = []
    any_emergency = curr.is_emergency

    for prev_text in prior_user_msgs:
        p_ctx = analyze_symptom_context(prev_text)
        if p_ctx.is_emergency:
            any_emergency = True
        for sym in ([p_ctx.primary_symptom] if p_ctx.primary_symptom else []) + p_ctx.associated_symptoms:
            if sym and sym not in seen_sym:
                seen_sym.add(sym)
                all_symptoms.append(sym)
        if p_ctx.duration and p_ctx.duration not in durations:
            durations.append(p_ctx.duration)
        if p_ctx.severity and p_ctx.severity not in severities:
            severities.append(p_ctx.severity)
        for m in p_ctx.mentioned_medicines:
            if m not in meds:
                meds.append(m)
        if p_ctx.focus_note and p_ctx.focus_note not in focus_notes:
            focus_notes.append(p_ctx.focus_note)

    for sym in ([curr.primary_symptom] if curr.primary_symptom else []) + curr.associated_symptoms:
        if sym and sym not in seen_sym:
            seen_sym.add(sym)
            all_symptoms.append(sym)
    if curr.duration and curr.duration not in durations:
        durations.append(curr.duration)
    if curr.severity and curr.severity not in severities:
        severities.append(curr.severity)
    for m in curr.mentioned_medicines:
        if m not in meds:
            meds.append(m)
    if curr.focus_note and curr.focus_note not in focus_notes:
        focus_notes.append(curr.focus_note)

    merged_primary = all_symptoms[0] if all_symptoms else None
    merged_assoc = all_symptoms[1:] if len(all_symptoms) > 1 else []
    merged_duration = "; ".join(durations) if durations else None
    merged_severity = "; ".join(severities) if severities else None
    merged_focus = " | ".join(focus_notes[:3])

    already_answered = []
    if merged_duration:
        already_answered.append("duration")
    if merged_severity:
        already_answered.append("severity")
    followup_hint = curr.followup_hint
    if already_answered:
        followup_hint = (
            f"Do NOT re-ask about {', '.join(already_answered)} already provided. "
            + (followup_hint or "Ask only 1 concise missing question if helpful.")
        )

    return SymptomContext(
        normalized_text=curr.normalized_text,
        is_emergency=curr.is_emergency or (any_emergency and curr.primary_symptom is None),
        primary_symptom=merged_primary,
        associated_symptoms=merged_assoc,
        duration=merged_duration,
        severity=merged_severity,
        mentioned_medicines=meds,
        focus_note=merged_focus,
        followup_hint=followup_hint,
    )


def format_symptom_context_for_prompt(ctx: SymptomContext) -> str:
    """Format concise structured guidance for Gemini (no canned reply text)."""
    if not ctx.primary_symptom and not ctx.is_emergency:
        return ""

    lines: List[str] = ["Structured Symptom Understanding:"]
    if ctx.is_emergency:
        lines.append(
            "- EMERGENCY SIGNAL DETECTED: Prioritize calm, immediate emergency escalation guidance "
            "(advise calling local emergency services or going to the nearest emergency department immediately)."
        )
    if ctx.primary_symptom:
        lines.append(f"- Primary symptom detected: {ctx.primary_symptom.replace('_', ' ')}")
    if ctx.associated_symptoms:
        lines.append(
            "- Associated symptom(s) mentioned: "
            + ", ".join(s.replace("_", " ") for s in ctx.associated_symptoms)
        )
    if ctx.duration:
        lines.append(f"- Duration mentioned: {ctx.duration}")
    if ctx.severity:
        lines.append(f"- Severity mentioned: {ctx.severity}")
    if ctx.mentioned_medicines:
        lines.append(f"- Medicine(s) already mentioned by user: {', '.join(ctx.mentioned_medicines)}")
    if ctx.focus_note:
        lines.append(f"- Tailor your explanation specifically to: {ctx.focus_note}")
    if ctx.followup_hint:
        lines.append(f"- Ask only 1–2 concise, high-value follow-up questions: {ctx.followup_hint}")
    lines.append(
        "- IMPORTANT: Do NOT give a generic boilerplate template. Do NOT automatically recommend paracetamol, "
        "acetaminophen, or ibuprofen — focus first on understanding the symptom, practical non-medication care, "
        "uncertainty, warning signs, and when to seek professional evaluation."
    )
    return "\n".join(lines)
