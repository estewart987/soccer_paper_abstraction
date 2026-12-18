"""Apply documented, non-LLM cleanup to completed Form 2 abstractions."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from medcurio_abstraction.population.recruited_population import (
    RecruitedPopulationProfile,
    write_profile,
    write_profile_markdown,
)

AGE_BIN_FIELDS = (
    "age_18_29_count",
    "age_30_39_count",
    "age_40_49_count",
    "age_50_plus_count",
)


def _append_note(record: dict[str, Any], note: str) -> None:
    existing = str(record.get("notes", "")).strip()
    if existing in {"", "Not Reported", "Not Applicable"}:
        record["notes"] = note
    elif note not in existing:
        record["notes"] = f"{existing} {note}"


def _record_change(
    changes: list[dict[str, str]],
    source_file: str,
    record_number: int,
    field: str,
    old_value: Any,
    new_value: Any,
    reason: str,
) -> None:
    changes.append(
        {
            "source_file": source_file,
            "record_number": str(record_number),
            "field": field,
            "old_value": json.dumps(old_value, ensure_ascii=False),
            "new_value": json.dumps(new_value, ensure_ascii=False),
            "reason": reason,
        }
    )


def clean_record(record: dict[str, Any], changes: list[dict[str, str]]) -> None:
    source_file = str(record["source_file"])
    record_number = int(record["recruited_population_record_number"])

    # The v4 prompt prohibits deriving these bins from means, ranges, percentages,
    # or individual-level information. Review of this run found that every
    # populated standard bin was derived rather than directly reported.
    for field in AGE_BIN_FIELDS:
        old_value = record[field]
        if old_value != "Not Reported":
            record[field] = "Not Reported"
            _record_change(
                changes,
                source_file,
                record_number,
                field,
                old_value,
                "Not Reported",
                "Removed a standard age-bin count derived from a mean, range, or other non-bin information.",
            )

    title = str(record["publication_title"])
    if title.startswith("Neurocognitive performance and mental health"):
        field = "recruitment_country"
        old_value = record[field]
        new_value = "Uncertain: Germany and/or the Netherlands"
        if old_value != new_value:
            record[field] = new_value
            _append_note(
                record,
                "Recruitment country is uncertain; the publication reports German or Dutch language and ethics review in Germany and the Netherlands, but does not clearly state recruitment country.",
            )
            _record_change(
                changes,
                source_file,
                record_number,
                field,
                old_value,
                new_value,
                "Kept the structured location concise and moved the supporting interpretation to notes.",
            )

    if source_file.startswith("Gallagher VT et al. - 2020"):
        field = "recruitment_institution_or_site"
        old_value = record[field]
        if str(old_value).startswith("Uncertain: Northwestern University"):
            record[field] = "Not Reported"
            _append_note(
                record,
                "Northwestern University IRB approval does not establish that participants were recruited there.",
            )
            _record_change(
                changes,
                source_file,
                record_number,
                field,
                old_value,
                "Not Reported",
                "Ethics-board approval alone does not establish a recruitment institution or site.",
            )


def review_flags(profile_path: Path, data: dict[str, Any]) -> list[dict[str, str]]:
    flags: list[dict[str, str]] = []
    stem = profile_path.name.removesuffix(".recruited-population.json")
    targets = {
        "Moore et al. - 2017": (
            "Shared recruitment totals are repeated across soccer and control records; verify group-specific denominators before aggregation.",
            "number_excluded_before_enrollment; number_enrolled; total_population_count; total_male_count",
        ),
        "Prien A et al. - 2020": (
            "Combined registration, eligibility, and exclusion counts are repeated across soccer and control records.",
            "number_screened; number_eligible; number_excluded_before_enrollment",
        ),
        "DeMessie et al. - 2026": (
            "The record contains competing baseline, longitudinal, and imaging-analysis denominators.",
            "number_completing_baseline_or_first_visit; total_population_count; total_male_count; total_female_count",
        ),
        "Strauss et al. - 2021": (
            "The publication reports conflicting healthy-control totals in narrative text and Table 2.",
            "number_enrolled; number_completing_baseline_or_first_visit; total_population_count",
        ),
    }
    for prefix, (reason, fields) in targets.items():
        if stem.startswith(prefix):
            flags.append(
                {
                    "source_file": str(data["recruited_population_records"][0]["source_file"]),
                    "review_reason": reason,
                    "fields_to_review": fields,
                }
            )
    return flags


def clean_directory(profile_dir: Path, review_dir: Path) -> tuple[int, int]:
    changes: list[dict[str, str]] = []
    flags: list[dict[str, str]] = []
    profile_count = 0

    for profile_path in sorted(profile_dir.glob("*.recruited-population.json")):
        data = json.loads(profile_path.read_text(encoding="utf-8"))
        flags.extend(review_flags(profile_path, data))
        before = len(changes)
        for record in data["recruited_population_records"]:
            clean_record(record, changes)
        if len(changes) > before:
            profile = RecruitedPopulationProfile.model_validate(data)
            write_profile(profile, profile_path)
            write_profile_markdown(profile, profile_path.with_suffix(".md"))
        profile_count += 1

    review_dir.mkdir(parents=True, exist_ok=True)
    change_path = review_dir / "form_2_recruited_population_gemini_3-7_flash_local_cleanup.csv"
    with change_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=(
                "source_file",
                "record_number",
                "field",
                "old_value",
                "new_value",
                "reason",
            ),
        )
        writer.writeheader()
        writer.writerows(changes)

    flag_path = review_dir / "form_2_recruited_population_gemini_3-7_flash_review_flags.csv"
    with flag_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=("source_file", "review_reason", "fields_to_review"),
        )
        writer.writeheader()
        writer.writerows(flags)

    return profile_count, len(changes)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile_dir", type=Path)
    parser.add_argument("--review-dir", type=Path, default=Path("output/review"))
    args = parser.parse_args()
    profiles, changes = clean_directory(args.profile_dir, args.review_dir)
    print(f"Reviewed {profiles} profiles; applied {changes} documented changes.")


if __name__ == "__main__":
    main()
