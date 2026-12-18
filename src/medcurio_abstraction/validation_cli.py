"""CLI for lightweight publication-profile validation."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from medcurio_abstraction.publication.pdf_extractor import ExtractedDocument
from medcurio_abstraction.publication.profile_validation import (
    validate_profile,
    write_validation_report,
)
from medcurio_abstraction.publication.publication_profile import PublicationProfile

console = Console()


def validate_one(
    extracted_json: Annotated[Path, typer.Argument(help="Extracted PDF JSON artifact")],
    profile_json: Annotated[Path, typer.Argument(help="Publication-profile JSON artifact")],
    output_dir: Annotated[
        Path, typer.Option("--output-dir", "-o", help="Directory for validation reports")
    ] = Path("output/validation"),
) -> None:
    """Validate one profile against its extracted PDF text without an LLM call."""

    document = ExtractedDocument.model_validate_json(extracted_json.read_text(encoding="utf-8"))
    profile = PublicationProfile.model_validate_json(profile_json.read_text(encoding="utf-8"))
    if profile.source_file != document.source_file:
        raise typer.BadParameter("Profile and extracted document source_file values do not match")

    report = validate_profile(profile, document)
    stem = profile_json.name.removesuffix(".profile.json")
    json_path = output_dir / f"{stem}.validation.json"
    markdown_path = output_dir / f"{stem}.validation.md"
    write_validation_report(report, json_path, markdown_path)
    console.print(f"Report: {markdown_path.resolve()}")
    console.print(
        f"Passed: {report.summary.passed}; needs review: {report.summary.needs_review}; "
        f"failed: {report.summary.failed}"
    )


def app() -> None:
    typer.run(validate_one)


if __name__ == "__main__":
    app()
