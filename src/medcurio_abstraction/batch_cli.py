"""CLI for resumable sequential publication processing."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from medcurio_abstraction.batch_pipeline import (
    BatchManifest,
    BatchStage,
    BatchStatus,
    run_abstraction_batch,
    run_analytic_population_batch,
    run_analytic_study_design_batch,
    run_exposure_assessment_batch,
    run_exposure_outcome_results_batch,
    run_exposure_representation_batch,
    run_extraction_batch,
    run_outcome_assessment_batch,
    run_outcome_representation_batch,
    run_recruited_population_batch,
    run_study_design_batch,
)

console = Console()

ONLY_STAGES = {
    BatchStage.RECRUITED_POPULATION,
    BatchStage.STUDY_DESIGN,
    BatchStage.EXPOSURE_ASSESSMENT,
    BatchStage.OUTCOME_ASSESSMENT,
    BatchStage.ANALYTIC_POPULATION,
    BatchStage.ANALYTIC_STUDY_DESIGN,
    BatchStage.EXPOSURE_REPRESENTATION,
    BatchStage.OUTCOME_REPRESENTATION,
    BatchStage.EXPOSURE_OUTCOME_RESULTS,
}

SIMPLE_RUNNERS = {
    BatchStage.EXTRACT: run_extraction_batch,
    BatchStage.ABSTRACT: run_abstraction_batch,
}

FILTERED_RUNNERS = {
    BatchStage.RECRUITED_POPULATION: run_recruited_population_batch,
    BatchStage.STUDY_DESIGN: run_study_design_batch,
    BatchStage.EXPOSURE_ASSESSMENT: run_exposure_assessment_batch,
    BatchStage.OUTCOME_ASSESSMENT: run_outcome_assessment_batch,
    BatchStage.ANALYTIC_POPULATION: run_analytic_population_batch,
    BatchStage.ANALYTIC_STUDY_DESIGN: run_analytic_study_design_batch,
    BatchStage.EXPOSURE_REPRESENTATION: run_exposure_representation_batch,
    BatchStage.OUTCOME_REPRESENTATION: run_outcome_representation_batch,
}


def run_batch(
    input_directory: Annotated[Path, typer.Argument(help="Directory containing top-level PDFs")],
    stage: Annotated[BatchStage, typer.Option("--stage", help="Pipeline stage to run")],
    output_root: Annotated[
        Path, typer.Option("--output-root", help="Root directory for generated artifacts")
    ] = Path("output"),
    force: Annotated[
        bool, typer.Option("--force", help="Reprocess matching completed outputs")
    ] = False,
    only: Annotated[
        str | None,
        typer.Option("--only", help="Process only this exact PDF filename or filename stem"),
    ] = None,
    exclude: Annotated[
        list[str] | None,
        typer.Option("--exclude", help="Exclude this exact PDF filename or stem; repeatable"),
    ] = None,
) -> None:
    """Run one resumable stage sequentially across a PDF directory."""

    if only is not None and stage not in ONLY_STAGES:
        raise typer.BadParameter(
            "--only currently applies to recruited-population, study-design, and "
            "exposure-assessment, outcome-assessment, analytic-population, and "
            "analytic-study-design stages"
        )
    if exclude and stage != BatchStage.EXPOSURE_OUTCOME_RESULTS:
        raise typer.BadParameter("--exclude currently applies only to exposure-outcome-results")
    manifest = _run_stage(stage, input_directory, output_root, force, only, exclude)

    latest: dict[str, BatchStatus] = {}
    for record in manifest.records:
        latest[record.source_path] = record.status
    completed = sum(status == BatchStatus.COMPLETED for status in latest.values())
    skipped = sum(status == BatchStatus.SKIPPED for status in latest.values())
    failed = sum(status == BatchStatus.FAILED for status in latest.values())
    console.print(f"Stage: {stage}")
    console.print(f"Completed: {completed}; skipped: {skipped}; failed: {failed}")


def _run_stage(
    stage: BatchStage,
    input_directory: Path,
    output_root: Path,
    force: bool,
    only: str | None,
    exclude: list[str] | None,
) -> BatchManifest:
    if runner := SIMPLE_RUNNERS.get(stage):
        return runner(input_directory, output_root, force=force)
    if runner := FILTERED_RUNNERS.get(stage):
        return runner(input_directory, output_root, force=force, only=only)
    return run_exposure_outcome_results_batch(
        input_directory,
        output_root,
        force=force,
        only=only,
        exclude=tuple(exclude or ()),
    )


def app() -> None:
    typer.run(run_batch)


if __name__ == "__main__":
    app()
