"""Compile Form 3 study-design abstractions into a reviewer-friendly CSV."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

FIELDNAMES = [
    "source_file",
    "recruited_population_or_component",
    "study_design_unit_description",
    "author_reported_design_label",
    "parent_study_context",
    "assigned_study_design",
    "assessment_timing",
    "same_individuals_followed_over_time",
    "temporal_direction",
    "selection_based_on_case_control_status",
    "cases_controls_nested_in_cohort_or_registry",
    "registry_database_or_existing_records_primary_source",
    "author_label_matches_assigned_design",
    "parent_vs_reported_design_note",
    "other_design_information",
    "human_review_required",
    "human_review_reasons",
    "publication_level_notes",
]


def _value(field: object) -> str:
    if not isinstance(field, dict):
        return ""
    value = field.get("value")
    return "" if value is None else str(value).strip()


def _yes_no(field: object) -> str:
    value = _value(field)
    lowered = value.casefold()
    if lowered == "yes" or lowered.startswith(("yes,", "yes;")):
        return "Yes"
    if lowered == "no" or lowered.startswith(("no,", "no;")):
        return "No"
    return value


def _row(
    source_file: str,
    record: dict[str, Any],
    publication_notes: object,
    publication_review: bool,
    publication_review_reasons: list[object],
) -> dict[str, str]:
    features = record.get("design_features", {})
    record_reasons = [str(value) for value in record.get("human_review_reasons", [])]
    all_reasons = list(
        dict.fromkeys([*record_reasons, *(str(value) for value in publication_review_reasons)])
    )
    return {
        "source_file": source_file,
        "recruited_population_or_component": _value(
            record.get("recruited_population_or_component")
        ),
        "study_design_unit_description": _value(record.get("study_design_unit_description")),
        "author_reported_design_label": _value(record.get("author_reported_design_label")),
        "parent_study_context": _value(record.get("parent_study_context")),
        "assigned_study_design": _value(record.get("assigned_study_design")),
        "assessment_timing": _value(features.get("assessment_timing")),
        "same_individuals_followed_over_time": _yes_no(
            features.get("same_individuals_followed_over_time")
        ),
        "temporal_direction": _value(features.get("temporal_direction")),
        "selection_based_on_case_control_status": _yes_no(
            features.get("selection_based_on_case_control_status")
        ),
        "cases_controls_nested_in_cohort_or_registry": _yes_no(
            features.get("cases_controls_nested_in_cohort_or_registry")
        ),
        "registry_database_or_existing_records_primary_source": _yes_no(
            features.get("registry_database_or_existing_records_primary_source")
        ),
        "author_label_matches_assigned_design": _yes_no(
            record.get("author_label_matches_assigned_design")
        ),
        "parent_vs_reported_design_note": _value(record.get("parent_vs_reported_design_note")),
        "other_design_information": _value(record.get("other_design_information")),
        "human_review_required": (
            "Yes" if record.get("human_review_required") or publication_review else "No"
        ),
        "human_review_reasons": " | ".join(all_reasons),
        "publication_level_notes": _value(publication_notes),
    }


def compile_study_design_csv(profile_paths: list[Path], destination: Path) -> list[dict[str, str]]:
    """Write one CSV row per study-design record without evidence/status columns."""

    rows: list[dict[str, str]] = []
    for path in profile_paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        source_file = str(data.get("source_file") or path.name.removesuffix(".study-design.json"))
        records = data.get("study_design_records", [])
        if not isinstance(records, list):
            raise TypeError(f"study_design_records must be a list: {path}")
        for record in records:
            if not isinstance(record, dict):
                raise TypeError(f"Study-design record must be an object: {path}")
            rows.append(
                _row(
                    source_file,
                    record,
                    data.get("publication_level_notes"),
                    bool(data.get("human_review_required")),
                    list(data.get("human_review_reasons", [])),
                )
            )

    rows.sort(key=lambda row: row["source_file"].casefold())
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)
    return rows
