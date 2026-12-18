"""Compile Form 4 exposure assessments into one CSV row per paper."""

from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path

from medcurio_abstraction.exposure.exposure_assessment import (
    ExposureAssessmentProfile,
    ExposureAssessmentRecord,
)

IDENTIFICATION_FIELDS = (
    "family_publication_code",
    "source_file",
    "publication_title",
    "publication_year",
)
METHOD_FIELDS = tuple(
    field for field in ExposureAssessmentRecord.model_fields if field not in IDENTIFICATION_FIELDS
)
SLOT_ORDER = (
    "self_report",
    "self_report_2",
    "athlete_log",
    "coach_report",
    "observation",
    "video",
    "sensor",
    "registry",
    "administrative_database",
    "sport_database",
)


def _base_slot(method: str) -> str:
    mapping = {
        "Self-report or interviewer-administered questionnaire/interview": "self_report",
        "Athlete log": "athlete_log",
        "Coach or team report": "coach_report",
        "Observer log or direct observation": "observation",
        "Video review": "video",
        "Sensor/device-based assessment": "sensor",
        "Registry data": "registry",
        "Administrative database": "administrative_database",
        "Other 1: Sport database": "sport_database",
    }
    if method in mapping:
        return mapping[method]
    slug = re.sub(r"[^a-z0-9]+", "_", method.casefold()).strip("_")
    return slug or "other_method"


def _stringify(value: object) -> str:
    if isinstance(value, list):
        return " | ".join(str(item) for item in value)
    return str(value)


def compile_exposure_assessment_csv(
    profile_paths: list[Path], destination: Path
) -> list[dict[str, str]]:
    """Write one CSV row per paper with a separate column block per method."""

    rows: list[dict[str, str]] = []
    used_slots: set[str] = set()

    for path in sorted(profile_paths, key=lambda item: item.name.casefold()):
        profile = ExposureAssessmentProfile.model_validate_json(path.read_text(encoding="utf-8"))
        records = sorted(
            profile.exposure_assessment_records,
            key=lambda item: item.exposure_assessment_record_number,
        )
        first = records[0]
        row = {field: _stringify(getattr(first, field)) for field in IDENTIFICATION_FIELDS}
        occurrence: Counter[str] = Counter()
        for record in records:
            base = _base_slot(record.method_used_to_obtain_heading_related_data)
            occurrence[base] += 1
            slot = base if occurrence[base] == 1 else f"{base}_{occurrence[base]}"
            used_slots.add(slot)
            dumped = record.model_dump(mode="json")
            for field in METHOD_FIELDS:
                row[f"{field}_{slot}"] = _stringify(dumped[field])
        rows.append(row)

    ordered_slots = [slot for slot in SLOT_ORDER if slot in used_slots]
    ordered_slots.extend(sorted(used_slots.difference(ordered_slots)))
    fieldnames = list(IDENTIFICATION_FIELDS)
    fieldnames.extend(f"{field}_{slot}" for slot in ordered_slots for field in METHOD_FIELDS)

    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)
    return rows
