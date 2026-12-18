"""CLI for compiling publication profiles into a review CSV."""

from enum import StrEnum
from importlib import import_module
from pathlib import Path
from typing import Annotated, Any

import typer
from rich.console import Console

from medcurio_abstraction.publication.review_compilation import (
    compile_profiles_csv,
    compile_review_csv,
)


class CompilationLevel(StrEnum):
    PUBLICATION_PROFILE = "publication-profile"
    RECRUITED_POPULATION = "recruited-population"
    STUDY_DESIGN = "study-design"
    EXPOSURE_ASSESSMENT = "exposure-assessment"
    OUTCOME_ASSESSMENT = "outcome-assessment"
    ANALYTIC_POPULATION = "analytic-population"
    ANALYTIC_STUDY_DESIGN = "analytic-study-design"
    EXPOSURE_REPRESENTATION = "exposure-representation"
    OUTCOME_REPRESENTATION = "outcome-representation"
    EXPOSURE_OUTCOME_RESULTS = "exposure-outcome-results"


console = Console()

COMPILERS = {
    CompilationLevel.STUDY_DESIGN: (
        "study.study_design_compilation",
        "compile_study_design_csv",
        "study-design records",
    ),
    CompilationLevel.EXPOSURE_ASSESSMENT: (
        "exposure.exposure_assessment_compilation",
        "compile_exposure_assessment_csv",
        "papers",
    ),
    CompilationLevel.OUTCOME_ASSESSMENT: (
        "outcomes.outcome_assessment_compilation",
        "compile_outcome_assessment_csv",
        "papers",
    ),
    CompilationLevel.ANALYTIC_POPULATION: (
        "analytics.analytic_population_compilation",
        "compile_analytic_population_csv",
        "papers",
    ),
    CompilationLevel.ANALYTIC_STUDY_DESIGN: (
        "analytics.analytic_study_design_compilation",
        "compile_analytic_study_design_csv",
        "papers",
    ),
    CompilationLevel.EXPOSURE_REPRESENTATION: (
        "exposure.exposure_representation_compilation",
        "compile_exposure_representation_csv",
        "papers",
    ),
    CompilationLevel.OUTCOME_REPRESENTATION: (
        "outcomes.outcome_representation_compilation",
        "compile_outcome_representation_csv",
        "papers",
    ),
    CompilationLevel.EXPOSURE_OUTCOME_RESULTS: (
        "exposure.exposure_outcome_results_compilation",
        "compile_exposure_outcome_results_csv",
        "model results",
    ),
}


def compile_profiles(
    profiles: Annotated[
        list[Path], typer.Argument(help="One or more publication-profile JSON files")
    ],
    validation_dir: Annotated[
        Path | None,
        typer.Option(
            "--validation-dir",
            help="Directory containing matching .validation.json reports",
        ),
    ] = None,
    output: Annotated[Path, typer.Option("--output", "-o", help="Destination review CSV")] = Path(
        "output/review/publication_profiles.csv"
    ),
    level: Annotated[
        CompilationLevel, typer.Option("--level", help="Abstraction level to compile")
    ] = CompilationLevel.PUBLICATION_PROFILE,
    review_flags: Annotated[
        Path | None,
        typer.Option(
            "--review-flags",
            help="Optional recruited-population human-review flags CSV",
        ),
    ] = None,
) -> None:
    """Compile validated profiles into one non-technical review table."""

    if level in COMPILERS:
        _compile_standard(level, profiles, output, validation_dir, review_flags)
        return
    if level == CompilationLevel.RECRUITED_POPULATION:
        _compile_recruited(profiles, output, validation_dir, review_flags)
        return
    _compile_publications(profiles, output, validation_dir, review_flags)


def _compile_recruited(
    profiles: list[Path],
    output: Path,
    validation_dir: Path | None,
    review_flags: Path | None,
) -> None:
    if validation_dir is not None:
        raise typer.BadParameter("--validation-dir does not apply to recruited populations")
    from medcurio_abstraction.population.population_compilation import (
        compile_recruited_population_csv,
    )

    rows = compile_recruited_population_csv(profiles, output, review_flags)
    console.print(f"Compiled {len(rows)} papers")
    console.print(f"Review CSV: {output.resolve()}")


def _compile_publications(
    profiles: list[Path],
    output: Path,
    validation_dir: Path | None,
    review_flags: Path | None,
) -> None:
    if review_flags is not None:
        raise typer.BadParameter("--review-flags applies only to recruited populations")
    if validation_dir is None:
        rows = compile_profiles_csv(profiles, output)
    else:
        pairs: list[tuple[Path, Path]] = []
        for profile in profiles:
            stem = profile.name.removesuffix(".profile.json")
            validation = validation_dir / f"{stem}.validation.json"
            if not validation.is_file():
                raise typer.BadParameter(f"Missing validation report: {validation}")
            pairs.append((profile, validation))
        rows = compile_review_csv(pairs, output)
    console.print(f"Compiled {len(rows)} publications")
    console.print(f"Review CSV: {output.resolve()}")


def _compile_standard(
    level: CompilationLevel,
    profiles: list[Path],
    output: Path,
    validation_dir: Path | None,
    review_flags: Path | None,
) -> None:
    if validation_dir is not None:
        raise typer.BadParameter(f"--validation-dir does not apply to {level.value}")
    if review_flags is not None:
        raise typer.BadParameter("--review-flags applies only to recruited populations")
    module_name, function_name, noun = COMPILERS[level]
    compiler: Any = getattr(import_module(f"medcurio_abstraction.{module_name}"), function_name)
    rows = compiler(profiles, output)
    suffix = ""
    if level == CompilationLevel.EXPOSURE_OUTCOME_RESULTS:
        suffix = f" from {len({row['source_file'] for row in rows})} papers"
    console.print(f"Compiled {len(rows)} {noun}{suffix}")
    console.print(f"Review CSV: {output.resolve()}")


def app() -> None:
    typer.run(compile_profiles)


if __name__ == "__main__":
    app()
