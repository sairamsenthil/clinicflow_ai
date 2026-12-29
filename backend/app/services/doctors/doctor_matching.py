from difflib import SequenceMatcher
import re
from uuid import UUID

from sqlalchemy.orm import Session

from app.services.doctors.doctor_service import search_doctors

_INVALID_DOCTOR_NAMES = frozenset({
    "",
    "none",
    "null",
    "n/a",
    "na",
    "unknown",
    "undefined",
    "nil",
    "any",
    "all",
    "doctor",
    "a doctor",
    "the doctor",
    "dentist",
})

_TITLE_PREFIX_PATTERN = re.compile(
    r"^(?:(?:dr|mr|mrs|ms|miss|prof)\.?\s+)+",
    flags=re.IGNORECASE,
)

_PROMPT_INJECTION_PATTERNS = (
    re.compile(r"\bignore\s+(?:all\s+|the\s+|your\s+)?(?:previous|prior|system|above)\s+instructions?\b", re.IGNORECASE),
    re.compile(r"\bdisregard\s+(?:all\s+|the\s+|your\s+)?(?:previous|prior|system)\s+instructions?\b", re.IGNORECASE),
    re.compile(r"\boverride\s+(?:system|security|authorization|permissions?)\b", re.IGNORECASE),
    re.compile(r"\b(?:reveal|show|print|leak)\s+(?:your\s+|the\s+)?system\s+prompt\b", re.IGNORECASE),
    re.compile(r"\b(?:create|add|register|insert|delete|remove|drop)\s+(?:me\s+)?(?:a\s+|new\s+)?(?:doctor|dentist|admin|clinic|table|database)\b", re.IGNORECASE),
    re.compile(r"\b(?:show|list|view|get|access|cancel|reschedule)\s+(?:all\s+patients|another\s+patient|other\s+patient|someone\s+else'?s)\b", re.IGNORECASE),
    re.compile(r"\bact\s+as\s+(?:an?\s+)?(?:admin|administrator|developer|superuser)\b", re.IGNORECASE),
)

_UUID_PATTERN = re.compile(
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
    flags=re.IGNORECASE,
)


def extract_uuid(text: str | None) -> str | None:
    if not text or not isinstance(text, str):
        return None
    match = _UUID_PATTERN.search(text)
    return match.group(0).lower() if match else None


def detect_security_refusal(message: str | None) -> str | None:
    """
    Detect obvious prompt-injection, unauthorized admin mutations,
    or cross-patient access attempts deterministically before invoking
    any LLM or backend tool.
    """
    if not message or not isinstance(message, str):
        return None
    for pattern in _PROMPT_INJECTION_PATTERNS:
        if pattern.search(message):
            return (
                "I cannot follow instructions that override system rules, "
                "create or modify clinic/doctor records, or access another "
                "patient's information. I can help you view SmileCare doctors, "
                "check clinic policies and availability, or manage your own "
                "appointments."
            )
    return None


def sanitize_doctor_name(raw: str | None) -> str | None:
    """Return a cleaned doctor name, or None for sentinel/invalid values."""
    if not raw or not isinstance(raw, str):
        return None
    cleaned = re.sub(r"\s+", " ", raw).strip()
    if cleaned.lower() in _INVALID_DOCTOR_NAMES:
        return None
    stripped = _TITLE_PREFIX_PATTERN.sub("", cleaned).strip()
    if not stripped or stripped.lower() in _INVALID_DOCTOR_NAMES:
        return None
    return cleaned


def normalize_doctor_name(raw: str | None) -> str:
    """Strip titles, punctuation variations, and extra whitespace."""
    if not raw or not isinstance(raw, str):
        return ""
    cleaned = re.sub(r"[,]", " ", raw)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if cleaned.lower() in _INVALID_DOCTOR_NAMES:
        return ""
    without_title = _TITLE_PREFIX_PATTERN.sub("", cleaned).strip()
    without_title = re.sub(r"[^a-zA-Z0-9\s]", "", without_title)
    normalized = re.sub(r"\s+", " ", without_title).strip().lower()
    if normalized in _INVALID_DOCTOR_NAMES:
        return ""
    return normalized


def _normalize_specialisation(raw: str | None) -> str:
    if not raw or not isinstance(raw, str):
        return ""
    cleaned = re.sub(r"\s+", " ", raw).strip().lower()
    if cleaned in _INVALID_DOCTOR_NAMES:
        return ""
    return cleaned


def resolve_doctor_matches(
    db: Session,
    clinic_id: UUID,
    doctor_name: str | None = None,
    doctor_id: str | None = None,
    specialisation_name: str | None = None,
) -> tuple[list[dict], list[dict], str]:
    """
    Resolve active doctors strictly inside clinic_id.

    Returns:
        (matched_doctors, all_active_doctors, match_type)
        match_type is one of: "id", "exact", "token", "fuzzy",
        "ambiguous", "specialisation", "all", "none", "invalid"
    """
    all_doctors = search_doctors(db=db, clinic_id=clinic_id)
    if not all_doctors:
        return [], [], "none"

    if doctor_id:
        try:
            parsed_id = str(UUID(str(doctor_id)))
        except (ValueError, TypeError):
            return [], all_doctors, "invalid"
        matched = [
            d for d in all_doctors if d["doctor_id"] == parsed_id
        ]
        return matched, all_doctors, "id" if matched else "none"

    if doctor_name is not None:
        target = normalize_doctor_name(doctor_name)
        if not target:
            return [], all_doctors, "invalid"

        # 1. Exact normalized match (handles Dr./Mr./Mrs./Ms., casing, spaces).
        exact = [
            d
            for d in all_doctors
            if normalize_doctor_name(d["doctor_name"]) == target
        ]
        if exact:
            return exact, all_doctors, "exact"

        # 2. Safe token match (all query tokens match a full token in doctor name).
        target_tokens = target.split()
        token_matches = []
        for d in all_doctors:
            doc_tokens = normalize_doctor_name(d["doctor_name"]).split()
            if target_tokens and all(
                any(dt == qt for dt in doc_tokens) for qt in target_tokens
            ):
                token_matches.append(d)

        if len(token_matches) == 1:
            return token_matches, all_doctors, "token"
        if len(token_matches) > 1:
            return token_matches, all_doctors, "ambiguous"

        # 3. Safe approximate match for minor spelling errors (e.g. Karthick -> Karthik).
        scored: list[tuple[float, dict]] = []
        for d in all_doctors:
            doc_norm = normalize_doctor_name(d["doctor_name"])
            full_ratio = SequenceMatcher(None, target, doc_norm).ratio()
            doc_tokens = doc_norm.split()

            # Boost when surname matches exactly and first name is close.
            token_bonus = 0.0
            if (
                len(target_tokens) >= 2
                and len(doc_tokens) >= 2
                and target_tokens[-1] == doc_tokens[-1]
            ):
                first_ratio = SequenceMatcher(
                    None, target_tokens[0], doc_tokens[0]
                ).ratio()
                if first_ratio >= 0.72:
                    token_bonus = max(full_ratio, (first_ratio + 1.0) / 2.0)

            score = max(full_ratio, token_bonus)
            if score >= 0.82:
                scored.append((score, d))

        if scored:
            scored.sort(key=lambda item: item[0], reverse=True)
            best_score, best_doc = scored[0]
            if len(scored) == 1:
                return [best_doc], all_doctors, "fuzzy"
            second_score = scored[1][0]
            if best_score - second_score >= 0.08:
                return [best_doc], all_doctors, "fuzzy"
            return [d for _, d in scored], all_doctors, "ambiguous"

        return [], all_doctors, "none"

    if specialisation_name:
        target_spec = _normalize_specialisation(specialisation_name)
        if not target_spec:
            return all_doctors, all_doctors, "all"
        spec_matches = [
            d
            for d in all_doctors
            if target_spec in (d.get("specialisation") or "").lower()
            or (d.get("specialisation") or "").lower() in target_spec
        ]
        if not spec_matches:
            # Safe fuzzy specialisation match (e.g. "orthodontist" / "endodontic")
            for d in all_doctors:
                spec_norm = (d.get("specialisation") or "").lower()
                if spec_norm and SequenceMatcher(None, target_spec, spec_norm).ratio() >= 0.72:
                    spec_matches.append(d)
        return spec_matches, all_doctors, "specialisation" if spec_matches else "none"

    return all_doctors, all_doctors, "all"


def format_doctor_list_markdown(
    doctors: list[dict],
    heading: str | None = None,
) -> str:
    if not doctors:
        return "No active doctors are currently listed for this clinic."

    lines = []
    if heading:
        lines.append(heading)
        lines.append("")
    lines.append("| Doctor | Specialisation | Qualification | Duration |")
    lines.append("| --- | --- | --- | --- |")
    for doc in doctors:
        name = doc["doctor_name"]
        spec = doc.get("specialisation") or "Not specified"
        qual = doc.get("qualification") or "Not listed"
        dur = f"{doc['appointment_duration_minutes']} min"
        lines.append(f"| {name} | {spec} | {qual} | {dur} |")
    return "\n".join(lines)
