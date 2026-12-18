"""Compile flat Form 6 analytic-population profiles into CSV."""

from __future__ import annotations

import csv
from pathlib import Path

from medcurio_abstraction.analytics.analytic_population import AnalyticPopulationProfile

FIELDNAMES = list(AnalyticPopulationProfile.model_fields)


def compile_analytic_population_csv(
    profile_paths: list[Path], destination: Path
) -> list[dict[str, str]]:
    """Write one table-ready CSV row per publication."""

    rows: list[dict[str, str]] = []
    for path in sorted(profile_paths, key=lambda item: item.name.casefold()):
        profile = AnalyticPopulationProfile.model_validate_json(path.read_text(encoding="utf-8"))
        dumped = profile.model_dump(mode="json")
        rows.append(
            {
                key: " | ".join(value) if isinstance(value, list) else str(value)
                for key, value in dumped.items()
            }
        )

    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)
    return rows
