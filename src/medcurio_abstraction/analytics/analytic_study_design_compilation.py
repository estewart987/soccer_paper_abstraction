"""Compile Form 7 analytic study designs into one CSV row per paper."""

from __future__ import annotations

import csv
from pathlib import Path

from medcurio_abstraction.analytics.analytic_study_design import (
    AnalyticStudyDesignProfile,
    AnalyticStudyDesignRecord,
)

IDENTIFICATION_FIELDS = (
    "family_publication_code",
    "source_file",
    "publication_title",
    "publication_year",
)
DESIGN_FIELDS = tuple(
    field for field in AnalyticStudyDesignRecord.model_fields if field not in IDENTIFICATION_FIELDS
)


def compile_analytic_study_design_csv(
    profile_paths: list[Path], destination: Path
) -> list[dict[str, str]]:
    """Write one CSV row per paper with numbered analytic-design column blocks."""

    rows: list[dict[str, str]] = []
    maximum_records = 0
    for path in sorted(profile_paths, key=lambda item: item.name.casefold()):
        profile = AnalyticStudyDesignProfile.model_validate_json(path.read_text(encoding="utf-8"))
        records = sorted(
            profile.analytic_study_design_records,
            key=lambda item: item.analytic_study_design_record_number,
        )
        maximum_records = max(maximum_records, len(records))
        first = records[0]
        row = {field: str(getattr(first, field)) for field in IDENTIFICATION_FIELDS}
        for position, record in enumerate(records, start=1):
            dumped = record.model_dump(mode="json")
            for field in DESIGN_FIELDS:
                row[f"{field}_design_{position}"] = str(dumped[field])
        rows.append(row)

    fieldnames = list(IDENTIFICATION_FIELDS)
    fieldnames.extend(
        f"{field}_design_{position}"
        for position in range(1, maximum_records + 1)
        for field in DESIGN_FIELDS
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)
    return rows
