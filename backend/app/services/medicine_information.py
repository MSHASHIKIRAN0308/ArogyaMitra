"""
Stage 5B+: Verified Medicine Identity Resolution & Explanation Engine.

Resolution sequence:
1. Preserve original OCR/extracted medicine text and separate name, strength, dosage form.
2. Reject strength-only or meaningless fragments (e.g., "200mg").
3. Resolve against verified Indian & international reference catalog (NLEM India, CDSCO,
   WHO EML, MedlinePlus) — exact brand, generic, active ingredient, and combination matches.
4. Query official US public labeling APIs (openFDA, DailyMed) using the normalized name.
5. For uncertain spelling/handwriting, return plausible candidates ONLY as unverified
   `possible_match` entries requiring manual confirmation.
6. Never cache failed or unverified lookups; allow retries and force_refresh on corrections.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Dict, List, Literal, Optional, Tuple

import httpx
from google import genai
from google.genai import types as genai_types

from app.core.config import get_settings
from app.schemas.prescription import ConfidenceLevel, MedicineInformationResponse
from app.services.indian_medicine_catalog import (
    resolve_medicine_identity,
)

logger = logging.getLogger(__name__)

OPENFDA_LABEL_URL = "https://api.fda.gov/drug/label.json"
DAILYMED_SPL_URL = "https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json"

# In-memory cache storing ONLY verified lookups so failed/unverified results are always retried.
_VERIFIED_LOOKUP_CACHE: Dict[Tuple[str, str, str], MedicineInformationResponse] = {}

MEDICINE_DISCLAIMERS: Dict[Literal["en", "te"], str] = {
    "en": (
        "This is general educational medicine information from verified reference sources. "
        "It does not replace personalized advice from your prescribing doctor or pharmacist. "
        "For minors, involve a parent or guardian and qualified healthcare professional."
    ),
    "te": (
        "ఇది ధృవీకరించబడిన వైద్య సమాచారం ఆధారంగా అందించిన సాధారణ అవగాహన మాత్రమే. "
        "ఇది మీ డాక్టర్ లేదా ఫార్మసిస్ట్ ఇచ్చే వ్యక్తిగత సలహాకు ప్రత్యామ్నాయం కాదు. "
        "పిల్లలకు సంబంధించిన మందుల నిర్ణయాలలో తల్లిదండ్రులు/సంరక్షకులు మరియు వైద్యుల సలహా తప్పనిసరి."
    ),
}

UNABLE_TO_IDENTIFY_MSG: Dict[Literal["en", "te"], str] = {
    "en": (
        "I could not confidently identify this medicine from the handwriting. "
        "Please verify the name with the prescribing doctor or pharmacist."
    ),
    "te": (
        "చేతివ్రాత నుండి ఈ మందు పేరును ఖచ్చితంగా గుర్తించలేకపోయాము. "
        "దయచేసి ప్రిస్క్రైబ్ చేసిన డాక్టర్ లేదా ఫార్మసిస్ట్‌తో మందు పేరును నిర్ధారించుకోండి."
    ),
}


def clear_medicine_lookup_cache() -> None:
    """Clear the verified medicine lookup cache (useful in tests or manual refreshes)."""
    _VERIFIED_LOOKUP_CACHE.clear()


def _clean_snippet(raw_list: Optional[List[str]], max_len: int = 450) -> Optional[str]:
    if not raw_list:
        return None
    joined = re.sub(r"\s+", " ", " ".join(str(x) for x in raw_list if x)).strip()
    if not joined:
        return None
    return joined[:max_len] + ("..." if len(joined) > max_len else "")


def _summarize_in_telugu(en_summary: str) -> str:
    """Translate verified English medicine summary into natural Telugu while keeping medicine names."""
    settings = get_settings()
    if not settings.is_gemini_configured or not en_summary:
        return en_summary
    try:
        client = genai.Client(
            api_key=settings.clean_gemini_api_key,
            http_options=genai_types.HttpOptions(timeout=20000),
        )
        resp = client.models.generate_content(
            model=settings.gemini_model,
            contents=en_summary,
            config=genai_types.GenerateContentConfig(
                system_instruction=(
                    "Translate the following verified medicine information into clear, simple Telugu (తెలుగు). "
                    "Keep medicine generic/brand names, active ingredients, units, and numbers in English. "
                    "Do not add new medical claims."
                ),
                temperature=0.2,
                max_output_tokens=500,
            ),
        )
        txt = (getattr(resp, "text", None) or "").strip()
        return txt or en_summary
    except Exception:
        return en_summary


def lookup_medicine_information(
    medicine_identifier: str,
    language: Literal["en", "te"] = "en",
    *,
    original_extracted_name: Optional[str] = None,
    strength: Optional[str] = None,
    dosage_form: Optional[str] = None,
    force_refresh: bool = False,
) -> MedicineInformationResponse:
    """
    Resolve medicine identity and look up verified medicine information from:
    1. Verified Indian & international reference catalog (NLEM India / CDSCO / WHO EML / MedlinePlus).
    2. openFDA Drug Label API (normalized name).
    3. DailyMed SPL API (normalized name).
    """
    original = (original_extracted_name or medicine_identifier or "").strip()
    today = datetime.now(timezone.utc).date().isoformat()

    parsed, status, entry, candidates, confidence = resolve_medicine_identity(
        medicine_identifier,
        explicit_strength=strength,
        explicit_form=dosage_form,
    )

    cache_key = (
        parsed.normalized_name,
        (parsed.strength or "").lower().replace(" ", ""),
        language,
    )
    if not force_refresh and parsed.normalized_name and cache_key in _VERIFIED_LOOKUP_CACHE:
        cached = _VERIFIED_LOOKUP_CACHE[cache_key]
        return cached.model_copy(
            update={
                "query": medicine_identifier,
                "original_extracted_name": original,
            }
        )

    # Reject strength-only or meaningless fragments
    if not parsed.normalized_name or len(re.findall(r"[a-z]", parsed.normalized_name)) < 2:
        return MedicineInformationResponse(
            query=medicine_identifier,
            found=False,
            verification_status="unable_to_identify",
            original_extracted_name=original,
            normalized_name=parsed.normalized_name or None,
            strength=parsed.strength,
            dosage_form=parsed.dosage_form,
            match_confidence=ConfidenceLevel.LOW,
            language=language,
            localized_summary=UNABLE_TO_IDENTIFY_MSG[language],
            safety_disclaimer=MEDICINE_DISCLAIMERS[language],
        )

    # 1. Exact verified match in Indian/international reference catalog
    if status == "verified" and entry is not None:
        # Only attribute a brand name if the user's query actually matched that brand
        # (never mislabel a generic prescription like "Metformin" as "Glycomet").
        matched_brand = next(
            (
                b
                for b in entry.brand_names
                if b.lower() == parsed.normalized_name
                or re.sub(r"\s+", " ", re.sub(r"\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|iu|%)", "", b.lower())).strip()
                == parsed.normalized_name
            ),
            None,
        )
        display_name = matched_brand or entry.generic_name
        en_summary = (
            f"{display_name}"
            + (f" ({entry.generic_name})" if matched_brand else "")
            + f": {entry.approved_uses}"
        )
        summary = _summarize_in_telugu(en_summary) if language == "te" else en_summary
        result = MedicineInformationResponse(
            query=medicine_identifier,
            found=True,
            verification_status="verified",
            original_extracted_name=original,
            normalized_name=parsed.normalized_name,
            verified_brand_name=matched_brand,
            verified_generic_name=entry.generic_name,
            active_ingredients=list(entry.active_ingredients),
            strength=parsed.strength or (entry.common_strengths[0] if entry.common_strengths else None),
            dosage_form=parsed.dosage_form,
            brand_names=list(entry.brand_names),
            category=entry.category,
            approved_uses=entry.approved_uses,
            how_it_works=entry.how_it_works,
            precautions=entry.precautions,
            common_side_effects=entry.common_side_effects,
            interaction_warnings=entry.interaction_warnings,
            storage_information=entry.storage_information,
            source_name=entry.source_name,
            source_url=entry.source_url,
            verification_date=today,
            match_confidence=ConfidenceLevel.HIGH,
            candidate_matches=[],
            language=language,
            localized_summary=summary,
            safety_disclaimer=MEDICINE_DISCLAIMERS[language],
        )
        _VERIFIED_LOOKUP_CACHE[cache_key] = result
        return result

    # 2. Query openFDA & DailyMed using the normalized name (NOT raw OCR string with noise/strength)
    safe_q = re.sub(r"[^A-Za-z0-9\s\-]", " ", parsed.cleaned_name).strip()
    if len(safe_q) >= 3:
        try:
            with httpx.Client(timeout=12.0) as client:
                fda_resp = client.get(
                    OPENFDA_LABEL_URL,
                    params={
                        "search": f'openfda.generic_name:"{safe_q}" OR openfda.brand_name:"{safe_q}"',
                        "limit": 5,
                    },
                )
                if fda_resp.status_code == 200:
                    results = fda_resp.json().get("results") or []
                    if results:
                        # Prefer single-ingredient exact match when query does not look like a combination
                        q_low = safe_q.lower()
                        is_combo_query = any(sep in q_low for sep in ("+", " and ", "/"))
                        best_item = results[0]
                        if not is_combo_query:
                            for cand in results:
                                o_cand = cand.get("openfda") or {}
                                subs = [s.lower() for s in (o_cand.get("substance_name") or [])]
                                gens = [g.lower() for g in (o_cand.get("generic_name") or [])]
                                if len(subs) == 1 and (q_low == subs[0] or q_low in subs[0]):
                                    best_item = cand
                                    break
                                if len(gens) == 1 and q_low == gens[0]:
                                    best_item = cand
                                    break
                        item = best_item
                        openfda = item.get("openfda") or {}
                        generic = (openfda.get("generic_name") or [None])[0]
                        substances = list(dict.fromkeys(openfda.get("substance_name") or []))
                        brands = list(dict.fromkeys(openfda.get("brand_name") or []))[:5]
                        manufacturer = (openfda.get("manufacturer_name") or [None])[0]
                        category = (openfda.get("pharm_class_epc") or [None])[0]
                        uses = _clean_snippet(item.get("indications_and_usage"))
                        how_it_works = _clean_snippet(item.get("mechanism_of_action") or item.get("clinical_pharmacology"))
                        precautions = _clean_snippet(
                            item.get("warnings_and_cautions") or item.get("precautions") or item.get("warnings")
                        )
                        side_effects = _clean_snippet(item.get("adverse_reactions"))
                        interactions = _clean_snippet(item.get("drug_interactions"))
                        storage = _clean_snippet(item.get("storage_and_handling"))
                        set_id = (openfda.get("spl_set_id") or [None])[0]
                        src_url = (
                            f"https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={set_id}"
                            if set_id
                            else "https://open.fda.gov/apis/drug/label/"
                        )
                        en_summary = (
                            f"Verified labeling for {generic or safe_q}: "
                            f"{uses or 'Refer to official labeling for approved uses.'}"
                        )
                        summary = _summarize_in_telugu(en_summary) if language == "te" else en_summary
                        result = MedicineInformationResponse(
                            query=medicine_identifier,
                            found=True,
                            verification_status="verified",
                            original_extracted_name=original,
                            normalized_name=parsed.normalized_name,
                            verified_brand_name=brands[0] if brands else None,
                            verified_generic_name=generic or safe_q,
                            active_ingredients=substances or ([generic] if generic else [safe_q]),
                            strength=parsed.strength,
                            dosage_form=parsed.dosage_form,
                            brand_names=brands,
                            manufacturer=manufacturer,
                            category=category,
                            approved_uses=uses,
                            how_it_works=how_it_works,
                            precautions=precautions,
                            common_side_effects=side_effects,
                            interaction_warnings=interactions,
                            storage_information=storage,
                            source_name="US FDA / openFDA Drug Label",
                            source_url=src_url,
                            verification_date=today,
                            match_confidence=ConfidenceLevel.HIGH,
                            candidate_matches=[],
                            language=language,
                            localized_summary=summary,
                            safety_disclaimer=MEDICINE_DISCLAIMERS[language],
                        )
                        _VERIFIED_LOOKUP_CACHE[cache_key] = result
                        return result

                dm_resp = client.get(
                    DAILYMED_SPL_URL,
                    params={"drug_name": safe_q, "pagesize": 1},
                )
                if dm_resp.status_code == 200:
                    dm_data = dm_resp.json().get("data") or []
                    if dm_data:
                        dm_entry = dm_data[0]
                        set_id = dm_entry.get("setid")
                        title = dm_entry.get("title") or safe_q
                        src_url = (
                            f"https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={set_id}"
                            if set_id
                            else "https://dailymed.nlm.nih.gov/"
                        )
                        en_summary = f"DailyMed official product listing found: {title}."
                        summary = _summarize_in_telugu(en_summary) if language == "te" else en_summary
                        result = MedicineInformationResponse(
                            query=medicine_identifier,
                            found=True,
                            verification_status="verified",
                            original_extracted_name=original,
                            normalized_name=parsed.normalized_name,
                            verified_generic_name=safe_q,
                            active_ingredients=[safe_q],
                            strength=parsed.strength,
                            dosage_form=parsed.dosage_form,
                            brand_names=[],
                            source_name="NIH NLM DailyMed",
                            source_url=src_url,
                            verification_date=today,
                            match_confidence=ConfidenceLevel.MEDIUM,
                            candidate_matches=[],
                            language=language,
                            localized_summary=summary,
                            safety_disclaimer=MEDICINE_DISCLAIMERS[language],
                        )
                        _VERIFIED_LOOKUP_CACHE[cache_key] = result
                        return result
        except Exception as exc:
            logger.warning("Medicine lookup external API error: %s", type(exc).__name__)

    # 3. Uncertain handwriting with plausible spelling candidates (NEVER auto-confirmed!)
    if status == "possible_match" and candidates:
        cand_names = ", ".join(
            f"{c.brand_name or c.generic_name} ({c.generic_name})" for c in candidates
        )
        msg = (
            f"Could not verify '{original}' as a confirmed medicine. Possible unverified matches with similar spelling: "
            f"{cand_names}. Please confirm the exact name using the original prescription, medicine packaging, or pharmacist."
            if language == "en"
            else f"'{original}' పేరును ఖచ్చితంగా ధృవీకరించలేకపోయాము. పోలిక ఉన్న అన్-వెరిఫైడ్ మందులు: {cand_names}. "
            "దయచేసి అసలు ప్రిస్క్రిప్షన్, ప్యాకేజింగ్ లేదా ఫార్మసిస్ట్‌తో సరిపోల్చుకోండి."
        )
        return MedicineInformationResponse(
            query=medicine_identifier,
            found=False,
            verification_status="possible_match",
            original_extracted_name=original,
            normalized_name=parsed.normalized_name,
            strength=parsed.strength,
            dosage_form=parsed.dosage_form,
            match_confidence=ConfidenceLevel.MEDIUM,
            candidate_matches=candidates,
            language=language,
            localized_summary=msg,
            safety_disclaimer=MEDICINE_DISCLAIMERS[language],
        )

    # 4. Unable to identify — never cache failed lookup, never invent uses
    return MedicineInformationResponse(
        query=medicine_identifier,
        found=False,
        verification_status="unable_to_identify",
        original_extracted_name=original,
        normalized_name=parsed.normalized_name,
        strength=parsed.strength,
        dosage_form=parsed.dosage_form,
        match_confidence=ConfidenceLevel.LOW,
        candidate_matches=[],
        language=language,
        localized_summary=UNABLE_TO_IDENTIFY_MSG[language],
        safety_disclaimer=MEDICINE_DISCLAIMERS[language],
    )
