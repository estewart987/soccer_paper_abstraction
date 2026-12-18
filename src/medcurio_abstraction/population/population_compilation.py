"""Compile Form 2 recruited-population profiles into one CSV row per paper."""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

from medcurio_abstraction.population.recruited_population import (
    RecruitedPopulationProfile,
    RecruitedPopulationRecord,
)

IDENTIFICATION_FIELDS = (
    "family_publication_code",
    "source_file",
    "publication_title",
    "publication_year",
)
POPULATION_FIELDS = tuple(
    field for field in RecruitedPopulationRecord.model_fields if field not in IDENTIFICATION_FIELDS
)
SLOT_ORDER = ("soccer", "soccer_2", "control", "control_2", "rhi_control")
REVIEW_FIELDS = ("human_review_required", "human_review_reason", "fields_to_review")


def _base_slot(group_type: str) -> str:
    if group_type == "Soccer group":
        return "soccer"
    if group_type == "Control group with minimal RHI exposure":
        return "control"
    if group_type == "Control group with non-soccer RHI exposure":
        return "rhi_control"
    return "other_population"


def _stringify(value: object) -> str:
    if isinstance(value, list):
        return " | ".join(str(item) for item in value)
    return str(value)


def _load_review_flags(path: Path | None) -> dict[str, dict[str, str]]:
    if path is None:
        return {}
    flags: dict[str, dict[str, str]] = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            source_file = row["source_file"]
            flags[source_file] = {
                "human_review_required": "Yes",
                "human_review_reason": row["review_reason"],
                "fields_to_review": row["fields_to_review"],
            }
    return flags


def compile_recruited_population_csv(
    profile_paths: list[Path],
    destination: Path,
    review_flags_path: Path | None = None,
) -> list[dict[str, str]]:
    """Write one CSV row per paper with a separate column block per population role."""

    review_flags = _load_review_flags(review_flags_path)
    rows: list[dict[str, str]] = []
    used_slots: set[str] = set()

    for path in sorted(profile_paths, key=lambda item: item.name.casefold()):
        profile = RecruitedPopulationProfile.model_validate_json(path.read_text(encoding="utf-8"))
        records = sorted(
            profile.recruited_population_records,
            key=lambda item: item.recruited_population_record_number,
        )
        first = records[0]
        row = {field: _stringify(getattr(first, field)) for field in IDENTIFICATION_FIELDS}
        occurrence: Counter[str] = Counter()
        for record in records:
            base = _base_slot(record.recruited_group_type)
            occurrence[base] += 1
            slot = base if occurrence[base] == 1 else f"{base}_{occurrence[base]}"
            used_slots.add(slot)
            dumped = record.model_dump(mode="json")
            for field in POPULATION_FIELDS:
                row[f"{field}_{slot}"] = _stringify(dumped[field])

        flag = review_flags.get(first.source_file)
        if flag:
            row.update(flag)
        else:
            row.update(
                {
                    "human_review_required": "No",
                    "human_review_reason": "",
                    "fields_to_review": "",
                }
            )
        rows.append(row)

    ordered_slots = [slot for slot in SLOT_ORDER if slot in used_slots]
    ordered_slots.extend(sorted(used_slots.difference(ordered_slots)))
    fieldnames = list(IDENTIFICATION_FIELDS)
    fieldnames.extend(f"{field}_{slot}" for slot in ordered_slots for field in POPULATION_FIELDS)
    fieldnames.extend(REVIEW_FIELDS)

    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)
    return rows
