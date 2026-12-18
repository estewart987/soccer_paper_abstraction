"""Compile Form 9 outcome representations into one CSV row per paper."""

from __future__ import annotations

import csv
from pathlib import Path

from medcurio_abstraction.outcomes.outcome_representation import (
    OutcomeRepresentationProfile,
    OutcomeRepresentationRecord,
)

IDENTIFICATION_FIELDS = (
    "family_publication_code",
    "source_file",
    "publication_title",
    "publication_year",
)
REPRESENTATION_FIELDS = tuple(
    field
    for field in OutcomeRepresentationRecord.model_fields
    if field not in IDENTIFICATION_FIELDS
)


def compile_outcome_representation_csv(
    profile_paths: list[Path], destination: Path
) -> list[dict[str, str]]:
    """Write one CSV row per paper with numbered outcome-representation blocks."""

    rows: list[dict[str, str]] = []
    maximum_records = 0
    for path in sorted(profile_paths, key=lambda item: item.name.casefold()):
        profile = OutcomeRepresentationProfile.model_validate_json(path.read_text(encoding="utf-8"))
        records = sorted(
            profile.outcome_representation_records,
            key=lambda item: item.outcome_representation_record_number,
        )
        maximum_records = max(maximum_records, len(records))
        first = records[0]
        row = {field: str(getattr(first, field)) for field in IDENTIFICATION_FIELDS}
        for position, record in enumerate(records, start=1):
            dumped = record.model_dump(mode="json")
            for field in REPRESENTATION_FIELDS:
                row[f"{field}_outcome_{position}"] = str(dumped[field])
        rows.append(row)

    fieldnames = list(IDENTIFICATION_FIELDS)
    fieldnames.extend(
        f"{field}_outcome_{position}"
        for position in range(1, maximum_records + 1)
        for field in REPRESENTATION_FIELDS
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)
    return rows
