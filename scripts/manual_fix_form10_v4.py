"""Apply deterministic post-review corrections to complete Form 10 v4 outputs."""

from __future__ import annotations

import json
from pathlib import Path

from medcurio_abstraction.exposure.exposure_outcome_results import (
    ExposureOutcomeResultsProfile,
    load_reference_packet,
    validate_reference_links,
    write_profile_markdown,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIRECTORY = (
    PROJECT_ROOT
    / "output"
    / "exposure_outcome_results"
    / "gemini-gemini-3.7-flash"
    / "exposure-outcome-results-v4"
)
REFERENCE_WORKBOOK = (
    PROJECT_ROOT
    / "instructions"
    / "Composite Reference Files Outcomes_Exposure_Design_Population.xlsx"
)
RUTHERFORD_PREFIX = (
    "Rutherford et al. - 2009 - Do UK university football club players suffer "
    "neuropsychological impairment"
)
MATSER_PREFIX = "Matser et al. - 1998 - Chronic traumatic brain injury"
PALMA_PREFIX = "Palma GB et al. - 2025 - Cognitive functioning"
RODRIGUES_PREFIX = "Rodrigues AC et al. - 2019 - No Evidence of Association"
MATSER_ADJUSTMENT_COVARIATES = (
    "Level of education, alcohol intake, number of general anesthesias, and number of "
    "concussions not sustained in soccer"
)


def _write_json(path: Path, value: object) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def main() -> None:
    corrected_files = 0
    removed_rutherford_records = 0
    removed_matser_records = 0
    corrected_matser_covariates = 0
    normalized_palma_values = 0
    removed_rodrigues_records = 0
    skipped_invalid_files: list[str] = []

    for path in sorted(OUTPUT_DIRECTORY.glob("*.exposure-outcome-results.json")):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            profile = ExposureOutcomeResultsProfile.model_validate(raw)
        except (json.JSONDecodeError, ValueError):
            skipped_invalid_files.append(path.name)
            continue

        if not profile.model_result_records:
            continue
        source_file = profile.model_result_records[0].source_file
        packet = load_reference_packet(REFERENCE_WORKBOOK, source_file)
        exposure_rows = {
            row["exposure_representation_record_id"]: row for row in packet.exposure_representations
        }
        outcome_rows = {
            row["outcome_representation_record_id"]: row for row in packet.outcome_representations
        }

        records = profile.model_result_records
        if source_file.startswith(RUTHERFORD_PREFIX):
            retained = [
                record
                for record in records
                if "FAS" not in record.reported_outcome_variable
                and "Controlled Oral Word" not in record.reported_outcome_variable
            ]
            removed_rutherford_records += len(records) - len(retained)
            records = retained

        if source_file.startswith(MATSER_PREFIX):
            excluded_outcomes = (
                "Fluency, animals",
                "Fluency, professions",
                "Puncture Test",
                "Total Raven score",
            )
            retained = [
                record
                for record in records
                if not (
                    record.outcome_linkage_status == "Unmatched"
                    and any(
                        outcome.casefold() in record.reported_outcome_variable.casefold()
                        for outcome in excluded_outcomes
                    )
                )
            ]
            removed_matser_records += len(records) - len(retained)
            records = retained
            for record in records:
                if (
                    record.adjustment_status == "Adjusted"
                    and record.covariates_adjusted_for == "Not Reported"
                ):
                    record.covariates_adjusted_for = MATSER_ADJUSTMENT_COVARIATES
                    corrected_matser_covariates += 1

        if source_file.startswith(PALMA_PREFIX):
            for record in records:
                for field in record.__class__.model_fields:
                    if getattr(record, field) == "Not reported":
                        setattr(record, field, "Not Reported")
                        normalized_palma_values += 1

        if source_file.startswith(RODRIGUES_PREFIX):
            retained = [
                record
                for record in records
                if not (
                    record.exposure_representation_record_id == "FF09-01-E02"
                    and "Simple reaction time" in record.reported_outcome_variable
                    and "Accuracy" in record.reported_outcome_variable
                    and record.effect_estimate_value.casefold() == "not reported"
                    and record.p_value.casefold() == "not reported"
                )
            ]
            removed_rodrigues_records += len(records) - len(retained)
            records = retained

        for number, record in enumerate(records, start=1):
            record.model_result_record_number = number
            record.analytic_population_reference = packet.family_publication_code
            exposure = exposure_rows.get(record.exposure_representation_record_id)
            if exposure is not None:
                record.rhi_exposure_label = exposure.get("RHI exposure label", "")
                record.exposure_representation = exposure.get("Exposure representation", "")
                record.reference_group = exposure.get("Reference Group", "")
                record.exposure_window = exposure.get("Exposure Window", "")
            outcome = outcome_rows.get(record.outcome_representation_record_id)
            if outcome is not None:
                record.harmonized_outcome_construct = outcome.get(
                    "harmonized_outcome_construct", ""
                )

        corrected = ExposureOutcomeResultsProfile(model_result_records=records)
        warnings = validate_reference_links(corrected, packet)
        _write_json(path, corrected.model_dump(mode="json"))
        write_profile_markdown(corrected, path.with_suffix(".md"))

        metadata_path = path.with_name(
            path.name.replace(".exposure-outcome-results.json", ".metadata.json")
        )
        if metadata_path.is_file():
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            metadata["schema_validation_warning_count"] = len(warnings)
            metadata["error_type"] = "SchemaValidationWarning" if warnings else None
            metadata["error_message"] = "; ".join(warnings) if warnings else None
            _write_json(metadata_path, metadata)
        corrected_files += 1

    print(f"Corrected complete files: {corrected_files}")
    print(f"Removed Rutherford FAS records: {removed_rutherford_records}")
    print(f"Removed Matser unqualified records: {removed_matser_records}")
    print(f"Corrected Matser covariate fields: {corrected_matser_covariates}")
    print(f"Normalized Palma values: {normalized_palma_values}")
    print(f"Removed Rodrigues untested records: {removed_rodrigues_records}")
    print(f"Skipped incomplete files: {len(skipped_invalid_files)}")
    for name in skipped_invalid_files:
        print(f"- {name}")


if __name__ == "__main__":
    main()
