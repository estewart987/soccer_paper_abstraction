"""Apply source-verified manual corrections to two Form 9 v3 profiles."""

from __future__ import annotations

from pathlib import Path

from medcurio_abstraction.outcomes.outcome_representation import (
    OutcomeRepresentationProfile,
    write_profile,
    write_profile_markdown,
)

BASE = Path("output/outcome_representations/gemini-gemini-3.7-flash/outcome-representation-v3")


def profile_path(prefix: str) -> Path:
    return next(BASE.glob(f"{prefix}*.outcome-representation.json"))


def fix_demessie() -> None:
    path = profile_path("DeMessie et al. - 2025")
    profile = OutcomeRepresentationProfile.model_validate_json(path.read_text(encoding="utf-8"))
    if len(profile.outcome_representation_records) == 10:
        return
    original = profile.outcome_representation_records
    fa, odi = original[0], original[1]

    metric_specs = [
        ("Diffusion MRI (DTI)", "Fractional anisotropy (FA)", fa),
        ("Diffusion MRI (DTI)", "Radial diffusivity (RD)", fa),
        ("Diffusion MRI (DTI)", "Axial diffusivity (AD)", fa),
        ("Diffusion MRI (DTI)", "Mean diffusivity (MD)", fa),
        ("Diffusion MRI (NODDI)", "Orientation dispersion index (ODI)", odi),
        ("Diffusion MRI (NODDI)", "Intracellular volume fraction (ICVF)", odi),
        ("Diffusion MRI (NODDI)", "Isotropic diffusion (ISO)", odi),
    ]
    records = []
    for number, (measure, metric, template) in enumerate(metric_specs, start=1):
        direction = template.outcome_direction_or_interpretation
        if metric not in {"Fractional anisotropy (FA)", "Orientation dispersion index (ODI)"}:
            direction = "Not Reported"
        records.append(
            template.model_copy(
                update={
                    "outcome_representation_record_number": number,
                    "reported_outcome_measure_instrument_test_biomarker_imaging_modality_or_clinical_assessment": measure,
                    "reported_score_subscale_metric_variable_or_clinical_result": metric,
                    "outcome_direction_or_interpretation": direction,
                    "outcome_representation_notes": "Not Reported",
                }
            )
        )
    for template in original[2:]:
        records.append(
            template.model_copy(
                update={
                    "outcome_representation_record_number": len(records) + 1,
                    "outcome_representation_notes": "Not Reported",
                }
            )
        )
    corrected = OutcomeRepresentationProfile(outcome_representation_records=records)
    write_profile(corrected, path)
    write_profile_markdown(corrected, path.with_suffix(".md"))


def fix_palma() -> None:
    path = profile_path("Palma GB et al. - 2025")
    profile = OutcomeRepresentationProfile.model_validate_json(path.read_text(encoding="utf-8"))
    if len(profile.outcome_representation_records) == 43:
        return
    records = []
    for template in profile.outcome_representation_records:
        old_number = template.outcome_representation_record_number
        if old_number == 2:
            # Simple-reaction accuracy was constant; heading correlations were not performed.
            continue
        time_points = (
            [("Follow-up assessment: T1 (one year after T0)")]
            if old_number == 15
            else ["Baseline: T0", "Follow-up assessment: T1 (one year after T0)"]
        )
        for time_point in time_points:
            records.append(
                template.model_copy(
                    update={
                        "outcome_representation_record_number": len(records) + 1,
                        "outcome_assessment_time_point_or_period": time_point,
                        "outcome_representation_notes": "Not Reported",
                    }
                )
            )
    corrected = OutcomeRepresentationProfile(outcome_representation_records=records)
    write_profile(corrected, path)
    write_profile_markdown(corrected, path.with_suffix(".md"))


if __name__ == "__main__":
    fix_demessie()
    fix_palma()
