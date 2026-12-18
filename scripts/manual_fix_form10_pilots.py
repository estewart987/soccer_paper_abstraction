"""Apply final Form 10 model-adjustment rules to the two v3 pilot outputs."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PILOT_DIR = (
    ROOT / "output/exposure_outcome_results/gemini-gemini-3.7-flash" / "exposure-outcome-results-v3"
)
LIPTON = next(PILOT_DIR.glob("Lipton*.exposure-outcome-results.json"))


def main() -> None:
    payload = json.loads(LIPTON.read_text(encoding="utf-8"))
    for record in payload["model_result_records"]:
        if record["model_result_record_number"] < 4:
            continue
        record["adjustment_status"] = "Unadjusted"
        record["covariates_adjusted_for"] = "Not Applicable"
        screening_note = (
            "Age, sex, education, and concussion history were evaluated as candidate "
            "covariates but none were retained in the final model."
        )
        notes = record["model_result_notes"]
        if screening_note not in notes:
            record["model_result_notes"] = f"{notes} {screening_note}"
    LIPTON.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Updated {LIPTON.name}")


if __name__ == "__main__":
    main()
