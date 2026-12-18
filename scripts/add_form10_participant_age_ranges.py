"""Add publication-level participant age ranges to the Form 10 master CSV."""

from __future__ import annotations

import argparse
import base64
import csv
import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from medcurio_abstraction.llm import ChatMessage, LiteLLMClient

ROOT = Path(__file__).resolve().parents[1]
PDF_DIR = ROOT / "RHI_systematic_review_papers"
MASTER_CSV = ROOT / "output/review/form_10_exposure_outcome_model_results_gemini_3-7_flash.csv"
OUTPUT_DIR = ROOT / "output/form_10_participant_age_ranges/gemini-gemini-3.7-flash"


class AgeRangeProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_file: str
    participant_age_range: str
    evidence_location: str


SYSTEM_PROMPT = """Extract the participant age range from the complete attached scientific
publication PDF. Return only JSON matching the schema.

Rules:
1. Extract the observed minimum-to-maximum age of the participants included in the study or analysis,
   not an age-at-first-exposure variable and not merely an eligibility criterion.
2. Prefer the overall participant range, formatted concisely as `<minimum>–<maximum> years`.
3. If no overall range is reported but distinct study groups have reported ranges, include each group
   and its range in one concise value, separated by ` | `.
4. If multiple analysis samples have materially different ranges, label each sample concisely.
5. Do not estimate a range from a mean, standard deviation, median, IQR, age categories, or a figure.
6. If the publication reports only means/dispersion or otherwise gives no observed minimum-to-maximum
   participant age, use exactly `Not Reported`.
7. For evidence_location, provide the PDF page and table/section where the range appears, or
   `Not Applicable` when the range is not reported.
8. Copy source_file exactly as supplied.
"""


def source_files() -> list[str]:
    with MASTER_CSV.open(encoding="utf-8-sig", newline="") as source:
        rows = csv.DictReader(source)
        return list(dict.fromkeys(row["source_file"] for row in rows))


def abstract_age_range(source_file: str, client: LiteLLMClient) -> AgeRangeProfile:
    pdf_path = PDF_DIR / source_file
    if not pdf_path.is_file():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")
    encoded_pdf = base64.b64encode(pdf_path.read_bytes()).decode("ascii")
    messages = [
        ChatMessage(role="system", content=SYSTEM_PROMPT),
        ChatMessage(
            role="user",
            content=[
                {"type": "text", "text": f"Source file: {source_file}"},
                {
                    "type": "file",
                    "file": {
                        "file_data": f"data:application/pdf;base64,{encoded_pdf}",
                        "filename": source_file,
                    },
                },
            ],
        ),
    ]
    response = client.complete(messages, response_model=AgeRangeProfile)
    profile = AgeRangeProfile.model_validate_json(response.content)
    if profile.source_file != source_file:
        raise ValueError(f"Source mismatch: expected {source_file}; got {profile.source_file}")
    return profile


def merge_csv(age_ranges: dict[str, str]) -> None:
    with MASTER_CSV.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        rows = list(reader)
        fieldnames = list(reader.fieldnames or [])
    if "participant_age_range" not in fieldnames:
        fieldnames.append("participant_age_range")
    for row in rows:
        row["participant_age_range"] = age_ranges[row["source_file"]]
    with MASTER_CSV.open("w", encoding="utf-8-sig", newline="") as destination:
        writer = csv.DictWriter(destination, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    client = LiteLLMClient()
    failures: list[str] = []
    ages: dict[str, str] = {}
    sources = source_files()
    for index, source_file in enumerate(sources, start=1):
        output_path = OUTPUT_DIR / f"{Path(source_file).stem}.participant-age-range.json"
        try:
            if output_path.is_file() and not args.force:
                profile = AgeRangeProfile.model_validate_json(
                    output_path.read_text(encoding="utf-8")
                )
            else:
                print(f"[{index}/{len(sources)}] {source_file}", flush=True)
                profile = abstract_age_range(source_file, client)
                output_path.write_text(
                    json.dumps(profile.model_dump(mode="json"), ensure_ascii=False, indent=2)
                    + "\n",
                    encoding="utf-8",
                )
            ages[source_file] = profile.participant_age_range
        except Exception as error:  # noqa: BLE001 - save progress and continue by paper
            failures.append(f"{source_file}: {type(error).__name__}: {error}")
            print(f"FAILED: {failures[-1]}", flush=True)
    if failures:
        print(f"Completed {len(sources) - len(failures)}; failed {len(failures)}")
        raise SystemExit(1)
    merge_csv(ages)
    print(f"Added participant_age_range for all publications in {MASTER_CSV}")


if __name__ == "__main__":
    main()
