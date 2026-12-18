"""Apply deterministic normalization to the six supplemental Form 10 outputs."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORM10_DIR = (
    ROOT / "output/exposure_outcome_results/gemini-gemini-3.7-flash" / "exposure-outcome-results-v4"
)
SAMPLE_DIR = ROOT / "output/form_10_analytic_sample_sizes/gemini-gemini-3.7-flash"
PREFIXES = ("Akkurt", "Bruno", "Carbuhn", "Cassoudesalle", "Marley", "Sarıakçalı")


def _write(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    normalized = 0
    for prefix in PREFIXES:
        path = next(FORM10_DIR.glob(f"{prefix}*.exposure-outcome-results.json"))
        payload = json.loads(path.read_text(encoding="utf-8"))
        for record in payload["model_result_records"]:
            for field, value in record.items():
                if value == "Not reported":
                    record[field] = "Not Reported"
                    normalized += 1
        _write(path, payload)

    sample_path = next(SAMPLE_DIR.glob("Akkurt*.analytic-sample-size.json"))
    sample_payload = json.loads(sample_path.read_text(encoding="utf-8"))
    for record in sample_payload["sample_sizes"]:
        record["analytic_sample_size"] = record["analytic_sample_size"].replace(
            "Sedanteries", "sedentary controls"
        )
    _write(sample_path, sample_payload)
    print(f"Normalized Not Reported values: {normalized}")
    print("Corrected Akkurt sample group label: Sedanteries -> sedentary controls")


if __name__ == "__main__":
    main()
