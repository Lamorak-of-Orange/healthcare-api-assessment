from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import date, datetime

# Sanity limits for spotting junk. These are assumptions, not your assessment's rules.
AGE_RANGE = (0, 130)
TEMPERATURE_RANGE = (90.0, 110.0)  # Fahrenheit


def clean_text(value):
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def parse_number(value, low, high):
    # bool is rejected because Python treats True as 1
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        number = float(value)
    except (ValueError, OverflowError):
        return None
    if not math.isfinite(number) or not low <= number <= high:
        return None
    return number


def parse_age(value):
    number = parse_number(value, *AGE_RANGE)
    if number is None or not number.is_integer():
        return None
    return int(number)


def parse_temperature(value):
    return parse_number(value, *TEMPERATURE_RANGE)


def parse_gender(value):
    text = clean_text(value)
    return text.upper() if text and text.upper() in ("M", "F") else None


def parse_blood_pressure(value):
    """Turn "120/80" into (120, 80)."""
    if not isinstance(value, str):
        return None
    match = re.fullmatch(r"\s*([0-9]{2,3})\s*/\s*([0-9]{2,3})\s*", value)
    if not match:
        return None
    systolic, diastolic = int(match[1]), int(match[2])
    return (systolic, diastolic) if systolic > diastolic else None


def parse_date(value):
    if not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


# field name -> function that returns a clean value, or None if invalid
PARSERS = {
    "patient_id": clean_text,
    "name": clean_text,
    "age": parse_age,
    "gender": parse_gender,
    "blood_pressure": parse_blood_pressure,
    "temperature": parse_temperature,
    "visit_date": parse_date,
    "diagnosis": clean_text,
    "medications": clean_text,  # "n/a" is kept: it is text, meaning none listed
}


@dataclass
class Patient:
    patient_id: str | None = None
    name: str | None = None
    age: int | None = None
    gender: str | None = None
    blood_pressure: tuple[int, int] | None = None
    temperature: float | None = None
    visit_date: date | None = None
    diagnosis: str | None = None
    medications: str | None = None
    data_issues: list[str] = field(default_factory=list)
    risk_score: int = 0

    @classmethod
    def from_dict(cls, raw):
        if not isinstance(raw, dict):
            return cls(data_issues=["record"])
        values = {key: parse(raw.get(key)) for key, parse in PARSERS.items()}
        data_issues = [key for key, value in values.items() if value is None]
        return cls(**values, data_issues=data_issues)
