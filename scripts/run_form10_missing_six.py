"""Run Form 10 for the six publications omitted from the composite workbook."""

from __future__ import annotations

import json
from pathlib import Path

from medcurio_abstraction.exposure.exposure_outcome_results import (
    ExposureOutcomeResultsProfile,
    Form10ReferencePacket,
    build_pdf_messages,
    validate_reference_links,
    write_profile,
    write_profile_markdown,
    write_raw_response,
)
from medcurio_abstraction.llm import LiteLLMClient

ROOT = Path(__file__).resolve().parents[1]
PDF_DIR = ROOT / "RHI_systematic_review_papers"
OUTPUT_DIR = (
    ROOT / "output/exposure_outcome_results/gemini-gemini-3.7-flash" / "exposure-outcome-results-v4"
)
MISSING_PREFIXES = (
    "Akkurt et al.",
    "Bruno and Rutherford",
    "Carbuhn and D'Silva",
    "Cassoudesalle H et al.",
    "Marley et al.",
    "Sarıakçalı et al.",
)


def _one_output(root: str, prefix: str, suffix: str) -> Path:
    matches = [
        path
        for path in (ROOT / "output" / root).rglob(f"{prefix}*{suffix}")
        if not path.name.endswith(".metadata.json")
    ]
    if len(matches) != 1:
        raise ValueError(f"Expected one {root} output for {prefix}; found {len(matches)}")
    return matches[0]


def _load(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_packet(prefix: str) -> Form10ReferencePacket:
    analytic = _load(_one_output("analytic_populations", prefix, ".analytic-population.json"))
    exposures = _load(
        _one_output("exposure_representations", prefix, ".exposure-representation.json")
    )["exposure_representation_records"]
    outcomes = _load(
        _one_output("outcome_representations", prefix, ".outcome-representation.json")
    )["outcome_representation_records"]
    source_file = str(analytic["source_file"])

    exposure_rows = []
    for record in exposures:
        number = int(record["exposure_representation_record_number"])
        exposure_rows.append(
            {
                "FF-PP": "",
                "source_file": source_file,
                "Exposure Rec Number": str(number),
                "exposure_representation_record_id": f"E{number:02d}",
                "RHI exposure label": str(record["exposure_measure_or_construct_represented"]),
                "Exposure representation": str(record["exposure_representation_type"]),
                "Reference Group": str(record["reference_or_comparison_group"]),
                "Exposure Window": str(record["exposure_window_represented"]),
                "Category labels or values": str(record["category_labels_or_values"]),
                "Cut points or thresholds": str(record["cut_points_or_thresholds"]),
                "Derivation method": str(record["derivation_method"]),
                "Transformation or scaling": str(record["transformation_or_scaling"]),
                "Notes": str(record["notes"]),
            }
        )

    outcome_rows = []
    for record in outcomes:
        item = dict(record)
        number = int(record["outcome_representation_record_number"])
        item["FF-PP"] = ""
        item["outcome_representation_record_id"] = f"O{number:02d}"
        outcome_rows.append({key: str(value) for key, value in item.items()})

    analytic_row = {key: str(value) for key, value in analytic.items()}
    analytic_row["FF-PP"] = ""
    return Form10ReferencePacket(
        family_publication_code="",
        source_file=source_file,
        analytic_population=analytic_row,
        exposure_representations=exposure_rows,
        outcome_representations=outcome_rows,
    )


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    client = LiteLLMClient()
    failures: list[str] = []
    for index, prefix in enumerate(MISSING_PREFIXES, start=1):
        packet = build_packet(prefix)
        pdf_path = PDF_DIR / packet.source_file
        output_path = OUTPUT_DIR / f"{pdf_path.stem}.exposure-outcome-results.json"
        review_path = output_path.with_suffix(".md")
        raw_path = OUTPUT_DIR / f"{pdf_path.stem}.raw-response.txt"
        if output_path.is_file():
            print(f"[{index}/6] SKIPPED {packet.source_file}", flush=True)
            continue
        print(f"[{index}/6] {packet.source_file}", flush=True)
        try:
            messages = build_pdf_messages(pdf_path, packet)
            user_content = messages[1].content
            if isinstance(user_content, list) and isinstance(user_content[0].get("text"), str):
                user_content[0]["text"] += (
                    "\n\nThe publication has no assigned FF-PP code. Return empty strings for "
                    "family_publication_code and analytic_population_reference exactly as supplied. "
                    "Use the supplied local E## and O## representation IDs."
                )
            response = client.complete(
                messages, response_model=ExposureOutcomeResultsProfile, validate_response=False
            )
            write_raw_response(response.raw_content or response.content, raw_path)
            profile = ExposureOutcomeResultsProfile.model_validate_json(response.content)
            warnings = validate_reference_links(profile, packet)
            if warnings:
                raise ValueError("; ".join(warnings))
            write_profile(profile, output_path)
            write_profile_markdown(profile, review_path)
            print(f"  completed: {len(profile.model_result_records)} records", flush=True)
        except Exception as error:  # noqa: BLE001 - preserve other completed papers
            failures.append(f"{packet.source_file}: {type(error).__name__}: {error}")
            print(f"  FAILED: {failures[-1]}", flush=True)
    print(f"Completed: {6 - len(failures)}; failed: {len(failures)}")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
