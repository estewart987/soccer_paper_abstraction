"""Compile Form 10 exposure-outcome results into one result-level CSV."""

from __future__ import annotations

import csv
from pathlib import Path

from medcurio_abstraction.exposure.exposure_outcome_results import (
    ExposureOutcomeResultRecord,
    ExposureOutcomeResultsProfile,
)


def compile_exposure_outcome_results_csv(
    profile_paths: list[Path], destination: Path
) -> list[dict[str, str]]:
    """Write one CSV row per model-result record across all supplied papers."""

    rows: list[dict[str, str]] = []
    seen_sources: set[str] = set()
    fieldnames = [
        "family_publication_code",
        "source_file",
        "model_result_record_number",
        "model_result_id",
        *(
            field
            for field in ExposureOutcomeResultRecord.model_fields
            if field
            not in {
                "family_publication_code",
                "source_file",
                "model_result_record_number",
            }
        ),
    ]

    for path in sorted(profile_paths, key=lambda item: item.name.casefold()):
        profile = ExposureOutcomeResultsProfile.model_validate_json(
            path.read_text(encoding="utf-8")
        )
        records = sorted(
            profile.model_result_records,
            key=lambda item: item.model_result_record_number,
        )
        if not records:
            raise ValueError(f"No model-result records in {path}")

        source = records[0].source_file
        if source in seen_sources:
            raise ValueError(f"Duplicate publication supplied: {source}")
        seen_sources.add(source)

        expected_numbers = list(range(1, len(records) + 1))
        actual_numbers = [record.model_result_record_number for record in records]
        if actual_numbers != expected_numbers:
            raise ValueError(f"Non-sequential result numbering in {path}: {actual_numbers}")

        for record in records:
            dumped = record.model_dump(mode="json")
            row = {
                "family_publication_code": record.family_publication_code,
                "source_file": source,
                "model_result_record_number": str(record.model_result_record_number),
                "model_result_id": (
                    f"{record.family_publication_code + '-' if record.family_publication_code else ''}"
                    f"SMR{record.model_result_record_number:03d}"
                ),
            }
            row.update(
                {
                    field: str(dumped[field])
                    for field in ExposureOutcomeResultRecord.model_fields
                    if field
                    not in {
                        "family_publication_code",
                        "source_file",
                        "model_result_record_number",
                    }
                }
            )
            rows.append(row)

    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)
    return rows
