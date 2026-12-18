"""Targeted PDF pass to add analytic sample size to the Form 10 master CSV."""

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
RESULT_ROOT = ROOT / "output/exposure_outcome_results/gemini-gemini-3.7-flash"
MASTER_CSV = ROOT / "output/review/form_10_exposure_outcome_model_results_gemini_3-7_flash.csv"
OUTPUT_DIR = ROOT / "output/form_10_analytic_sample_sizes/gemini-gemini-3.7-flash"


class SampleSizeRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_result_record_number: int
    analytic_sample_size: str


class SampleSizeProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sample_sizes: list[SampleSizeRecord]


SYSTEM_PROMPT = """You are adding model-specific analytic sample sizes to completed Form 10
exposure-outcome result records. Read the complete attached publication PDF and inspect every supplied
result record.

For every supplied model_result_record_number, return exactly one sample_sizes entry with:
- model_result_record_number: copied exactly.
- analytic_sample_size: the number of human subjects included in that specific statistical analysis.

Rules:
1. Prefer an explicitly reported model-specific N from the result table, table footnote, figure,
   methods, or results text.
2. If the publication reports one analytic sample for the applicable analysis and gives no indication
   that the specific model used a different N, use that analytic sample size.
3. Account for subgroup, stratified, complete-case, imaging, follow-up, or outcome-specific samples.
   Use the subgroup/model N rather than the overall recruited sample when they differ.
4. For a comparison model containing multiple groups, report the total N analyzed in that model when
   available. If only group counts are explicitly given and clearly comprise the complete analysis,
   report them as `total N (group n + group n)`, preserving the group labels concisely.
5. Do not mistake observations, tests, headers, impacts, person-visits, hemispheres, brain regions, or
   repeated measurements for subjects.
6. Do not calculate an N from percentages, degrees of freedom, p-values, or other statistics.
7. If the model-specific or applicable analytic N cannot be established, use exactly `Not Reported`.
8. Return each result exactly once, in the supplied order. Never omit, combine, or invent records.
Return only JSON matching the schema; no Markdown or commentary.
"""


def profile_paths() -> list[Path]:
    pilots = [
        next(
            (RESULT_ROOT / "exposure-outcome-results-v3").glob(
                "Abreau*.exposure-outcome-results.json"
            )
        ),
        next(
            (RESULT_ROOT / "exposure-outcome-results-v3").glob(
                "Lipton*.exposure-outcome-results.json"
            )
        ),
    ]
    return pilots + sorted(
        (RESULT_ROOT / "exposure-outcome-results-v4").glob("*.exposure-outcome-results.json")
    )


def find_pdf(source_file: str) -> Path:
    path = PDF_DIR / source_file
    if not path.is_file():
        raise FileNotFoundError(f"PDF not found: {path}")
    return path


def abstract_sizes(path: Path, client: LiteLLMClient) -> SampleSizeProfile:
    payload = json.loads(path.read_text(encoding="utf-8"))
    records = payload["model_result_records"]
    source_file = records[0]["source_file"]
    pdf_path = find_pdf(source_file)
    compact_records = [
        {
            "model_result_record_number": item["model_result_record_number"],
            "result_location": item["result_location"],
            "reported_exposure_variable": item["reported_exposure_variable"],
            "reported_outcome_variable": item["reported_outcome_variable"],
            "subgroup_or_stratification": item["subgroup_or_stratification"],
            "model_type": item["model_type"],
            "model_result_notes": item["model_result_notes"],
        }
        for item in records
    ]
    encoded_pdf = base64.b64encode(pdf_path.read_bytes()).decode("ascii")
    messages = [
        ChatMessage(role="system", content=SYSTEM_PROMPT),
        ChatMessage(
            role="user",
            content=[
                {
                    "type": "text",
                    "text": (
                        f"Source file: {source_file}\n"
                        "Existing Form 10 records:\n"
                        + json.dumps(compact_records, ensure_ascii=False)
                    ),
                },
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
    response = client.complete(messages, response_model=SampleSizeProfile)
    profile = SampleSizeProfile.model_validate_json(response.content)
    expected = [item["model_result_record_number"] for item in records]
    actual = [item.model_result_record_number for item in profile.sample_sizes]
    if actual != expected:
        raise ValueError(
            f"Record-number mismatch for {source_file}: expected {expected}; got {actual}"
        )
    return profile


def merge_csv(sizes_by_source: dict[str, dict[int, str]]) -> None:
    with MASTER_CSV.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        rows = list(reader)
        fieldnames = list(reader.fieldnames or [])
    if "analytic_sample_size" not in fieldnames:
        fieldnames.append("analytic_sample_size")
    for row in rows:
        number = int(row["model_result_record_number"])
        row["analytic_sample_size"] = sizes_by_source[row["source_file"]][number]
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
    sizes_by_source: dict[str, dict[int, str]] = {}
    paths = profile_paths()
    for index, path in enumerate(paths, start=1):
        payload = json.loads(path.read_text(encoding="utf-8"))
        source_file = payload["model_result_records"][0]["source_file"]
        output_path = OUTPUT_DIR / f"{Path(source_file).stem}.analytic-sample-size.json"
        try:
            if output_path.is_file() and not args.force:
                profile = SampleSizeProfile.model_validate_json(
                    output_path.read_text(encoding="utf-8")
                )
            else:
                print(f"[{index}/{len(paths)}] {source_file}", flush=True)
                profile = abstract_sizes(path, client)
                output_path.write_text(
                    json.dumps(profile.model_dump(mode="json"), indent=2) + "\n",
                    encoding="utf-8",
                )
            sizes_by_source[source_file] = {
                item.model_result_record_number: item.analytic_sample_size
                for item in profile.sample_sizes
            }
        except Exception as error:  # noqa: BLE001 - preserve completed work and continue
            failures.append(f"{source_file}: {type(error).__name__}: {error}")
            print(f"FAILED: {failures[-1]}", flush=True)
    if failures:
        print(f"Completed {len(paths) - len(failures)}; failed {len(failures)}")
        raise SystemExit(1)
    merge_csv(sizes_by_source)
    print(f"Added analytic_sample_size for all records in {MASTER_CSV}")


if __name__ == "__main__":
    main()
