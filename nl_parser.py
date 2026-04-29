import json
import re
from datetime import datetime
from typing import Any

from spellchecker import SpellChecker
from transformers import Pipeline, pipeline

_MODEL_NAME = "google/flan-t5-small"
_model: Pipeline | None = None

_DOMAIN_WORDS = [
    "vet", "vets", "groom", "grooming", "flea", "rabies", "deworming",
    "spay", "neuter", "heartworm", "kibble", "leash", "crate", "litter",
    "feline", "canine", "pawpal", "worming", "vaccination", "vaccinate",
    "medic", "meds", "vaccine", "parvovirus",
]
_spell = SpellChecker()
_spell.word_frequency.load_words(_DOMAIN_WORDS)

_HIGH_KEYWORDS = [
    "medicine",
    "medic",
    "vet",
    "vaccine",
    "vaccination",
    "shots",
    "surgery",
    "injury",
    "clinic",
    "urgent",
    "emergency",
    "pill",
    "tablet",
]
_LOW_KEYWORDS = [
    "brush",
    "groom",
    "play",
    "treat",
    "treats",
    "spa",
    "trim",
    "clean",
    "optional",
    "fun",
]
_DURATION_KEYWORDS = {
    "walk": 30,
    "exercise": 30,
    "groom": 20,
    "bath": 20,
    "feed": 10,
    "feeding": 10,
    "food": 10,
    "vet": 60,
    "medicine": 60,
    "medic": 60,
    "vaccine": 60,
    "vaccination": 60,
    "shots": 60,
}
_TIME_KEYWORDS = {
    "morning": (9, 0),
    "afternoon": (15, 0),
    "evening": (19, 0),
    "night": (20, 0),
    "tonight": (20, 0),
    "noon": (12, 0),
    "midnight": (0, 0),
}

_SKIP_CAPS = frozenset({
    "I", "AM", "PM", "No", "Yes", "Ok", "PawPal",
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
    "January", "February", "March", "April", "May", "June", "July", "August",
    "September", "October", "November", "December",
})


def _swap_unknown_names(text: str, owner_name: str | None, pet_name: str | None) -> str:
    """Replace mid-sentence capitalized words that aren't the owner or pet name with pet_name."""
    if not pet_name:
        return text
    known = {n.lower() for n in (owner_name, pet_name) if n}
    tokens = text.split()
    result = []
    for i, token in enumerate(tokens):
        alpha = re.sub(r"[^a-zA-Z'-]", "", token)
        if (i > 0 and alpha and alpha[0].isupper()
                and alpha not in _SKIP_CAPS
                and alpha.lower() not in known):
            punct = re.sub(r"[a-zA-Z'-]", "", token)
            result.append(pet_name + punct)
        else:
            result.append(token)
    return " ".join(result)


def _correct_typos(text: str) -> str:
    tokens = text.split()
    result = []
    for token in tokens:
        alpha = re.sub(r"[^a-zA-Z]", "", token)
        if len(alpha) > 2 and _spell.unknown([alpha.lower()]):
            fix = _spell.correction(alpha.lower())
            if fix and fix != alpha.lower():
                fixed_token = token.replace(alpha, fix.upper() if alpha.isupper() else fix.capitalize() if alpha[0].isupper() else fix)
                result.append(fixed_token)
                continue
        result.append(token)
    return " ".join(result)


def _get_model() -> Pipeline:
    global _model
    if _model is None:
        print("Loading AI model — this may take a moment on first use...", flush=True)
        _model = pipeline("text-generation", model=_MODEL_NAME, device=-1)
        print("AI model loaded.", flush=True)
    return _model


def _build_prompt(text: str) -> str:
    return (
        "Extract a pet care task from the following user request. "
        "Respond with only valid JSON. Do not add any explanation. "
        "Use the fields: title, duration, priority, frequency, interval_days, preferred_hour, preferred_minute. "
        "duration must be an integer expressed in minutes. "
        "frequency must be one of: daily, weekly, custom. "
        "If frequency is custom, include interval_days. "
        "If no preferred time is given, omit preferred_hour and preferred_minute. "
        f"User text: \"{text.strip()}\""
    )


def _extract_json(text: str) -> dict | None:
    body_match = re.search(r"\{.*\}", text, flags=re.S)
    if not body_match:
        return None

    candidate = body_match.group(0)
    try:
        parsed = json.loads(candidate)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        cleaned = re.sub(r"(\w+)\s*:\s*'([^']*)'", r'"\1": "\2"', candidate)
        cleaned = cleaned.replace("'", '"')
        cleaned = re.sub(r",\s*\}", "}", cleaned)
        try:
            parsed = json.loads(cleaned)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None


def _find_frequency(text: str) -> tuple[str, int | None]:
    if re.search(r"\bevery\s+day\b|\bdaily\b|\beach\s+day\b", text):
        return "daily", None

    if re.search(r"\bevery\s+week\b|\bweekly\b|\beach\s+week\b", text):
        return "weekly", None

    every_n_days = re.search(r"\bevery\s+(\d+)\s+days?\b", text)
    if every_n_days:
        return "custom", int(every_n_days.group(1))

    every_n_weeks = re.search(r"\bevery\s+(\d+)\s+weeks?\b", text)
    if every_n_weeks:
        return "custom", int(every_n_weeks.group(1)) * 7

    if re.search(r"\bevery\s+other\s+day\b", text):
        return "custom", 2
    if re.search(r"\bevery\s+other\s+week\b", text):
        return "custom", 14

    if re.search(r"\b(?:weekday|weekdays)\b", text):
        return "custom", 1

    return "daily", None


def _find_duration(text: str) -> int:
    hours = re.search(r"(\d+)\s*hours?\b", text)
    if hours:
        return int(hours.group(1)) * 60

    minutes = re.search(r"(\d+)\s*(?:minutes?|mins?)\b", text)
    if minutes:
        return int(minutes.group(1))

    for keyword, default in _DURATION_KEYWORDS.items():
        if keyword in text:
            return default

    return 15


def _find_priority(text: str) -> str:
    if any(word in text for word in _HIGH_KEYWORDS):
        return "high"
    if any(word in text for word in _LOW_KEYWORDS):
        return "low"
    return "medium"


def _find_time(text: str) -> tuple[int | None, int | None]:
    explicit = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", text)
    if explicit:
        hour = int(explicit.group(1))
        minute = int(explicit.group(2) or 0)
        period = explicit.group(3).lower()
        if hour == 12:
            hour = 0 if period == "am" else 12
        elif period == "pm":
            hour += 12
        return hour, minute

    explicit_24 = re.search(r"\b(\d{1,2}):(\d{2})\b", text)
    if explicit_24:
        hour = int(explicit_24.group(1))
        minute = int(explicit_24.group(2))
        if 0 <= hour < 24 and 0 <= minute < 60:
            return hour, minute

    for word, (hour, minute) in _TIME_KEYWORDS.items():
        if word in text:
            return hour, minute

    return None, None


def _clean_title(text: str) -> str:
    cleaned = text.strip()
    cleaned = re.sub(r"\b(remind me to|remind me|please|kindly|schedule|set a reminder to|set reminder to|need to|should)\b", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\bevery\s+\d+\s+days?\b", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\bevery\s+\d+\s+weeks?\b", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\bevery\s+other\s+day\b|\bevery\s+other\s+week\b", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\bdaily\b|\bweekly\b|\beach\s+day\b|\beach\s+week\b|\bweekday\b|\bweekdays\b", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\b(at|around|by|in the)\s+\d{1,2}(?::\d{2})?\s*(am|pm)\b", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\b(at|around|by|in the)\s+(morning|afternoon|evening|night|tonight|noon|midnight)\b", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\bfor\s+\d+\s*(?:minutes?|mins?|hours?)\b", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\b\d+\s*(?:minutes?|mins?|hours?)\b", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\b(at|around|by|in the)\b", "", cleaned, flags=re.I)
    cleaned = re.sub(r"[^\w\s'-]", "", cleaned)
    cleaned = cleaned.strip()
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    if not cleaned:
        cleaned = text.strip()
    return cleaned[0].upper() + cleaned[1:] if cleaned else cleaned


def _normalize_parsed(output: dict[str, Any]) -> dict | None:
    frequency = output.get("frequency", "daily")
    if frequency not in {"daily", "weekly", "custom"}:
        frequency = "daily"

    duration = output.get("duration")
    if isinstance(duration, str) and duration.isdigit():
        duration = int(duration)
    elif isinstance(duration, (int, float)):
        duration = int(duration)
    else:
        duration = _find_duration(output.get("title", ""))

    priority = output.get("priority", "medium")
    priority = priority.lower()
    if priority not in {"low", "medium", "high"}:
        priority = _find_priority(output.get("title", ""))

    result = {
        "title": output.get("title", "").strip() or output.get("text", "").strip(),
        "duration": duration,
        "priority": priority,
        "frequency": frequency,
    }

    if frequency == "custom":
        interval_days = output.get("interval_days")
        if isinstance(interval_days, str) and interval_days.isdigit():
            interval_days = int(interval_days)
        elif isinstance(interval_days, (int, float)):
            interval_days = int(interval_days)
        if interval_days:
            result["interval_days"] = interval_days

    preferred_hour = output.get("preferred_hour")
    preferred_minute = output.get("preferred_minute")
    if preferred_hour is not None:
        try:
            preferred_hour = int(preferred_hour)
            preferred_minute = int(preferred_minute or 0)
            result["preferred_hour"] = preferred_hour
            result["preferred_minute"] = preferred_minute
        except (TypeError, ValueError):
            pass

    if not result["title"]:
        result["title"] = _clean_title(output.get("text", ""))

    return result


def _call_ai_parser(text: str) -> dict | None:
    model = _get_model()
    print("Parsing task with AI...", flush=True)
    prompt = _build_prompt(text)
    response = model(prompt, max_length=256, do_sample=False, return_full_text=False)
    if not response or not isinstance(response, list):
        return None
    output_text = response[0].get("generated_text", "")
    parsed = _extract_json(output_text)
    if parsed:
        parsed["text"] = text
        return _normalize_parsed(parsed)
    return None


def parse_task_nl(text: str, owner_name: str | None = None, pet_name: str | None = None) -> dict | None:
    """Return structured task data parsed from natural language, or None on failure."""
    if not text or not text.strip():
        return None

    text = _correct_typos(text)
    text = _swap_unknown_names(text, owner_name, pet_name)
    ai_result = _call_ai_parser(text)
    if ai_result:
        return ai_result

    normalized = text.lower()
    frequency, interval_days = _find_frequency(normalized)
    duration = _find_duration(normalized)
    priority = _find_priority(normalized)
    preferred_hour, preferred_minute = _find_time(normalized)
    title = _clean_title(text)

    result = {
        "title": title,
        "duration": duration,
        "priority": priority,
        "frequency": frequency,
    }
    if frequency == "custom" and interval_days is not None:
        result["interval_days"] = interval_days
    if preferred_hour is not None:
        result["preferred_hour"] = preferred_hour
        result["preferred_minute"] = preferred_minute or 0

    return result
