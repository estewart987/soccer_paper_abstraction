"""Command-line interface for publication extraction."""

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from medcurio_abstraction.publication.pdf_extractor import (
    extract_pdf,
    write_extraction,
    write_review_markdown,
)

console = Console()


def extract_one_pdf(
    pdf: Annotated[Path, typer.Argument(help="Path to exactly one PDF")],
    output_dir: Annotated[
        Path, typer.Option("--output-dir", "-o", help="Directory for extraction JSON")
    ] = Path("output/extracted"),
) -> None:
    """Extract one PDF into page-aware JSON."""

    document = extract_pdf(pdf)
    output_path = output_dir / f"{pdf.stem}.extracted.json"
    review_path = output_dir / f"{pdf.stem}.extracted.md"
    write_extraction(document, output_path)
    write_review_markdown(document, review_path)

    table = Table(title="PDF extraction summary")
    table.add_column("Document")
    table.add_column("Pages", justify="right")
    table.add_column("Needs OCR")
    table.add_column("Output")
    table.add_row(
        document.source_file,
        str(document.page_count),
        ", ".join(map(str, document.pages_needing_ocr)) or "None",
        str(output_path.resolve()),
    )
    console.print(table)
    console.print(f"Review view: {review_path.resolve()}")


def app() -> None:
    """Run the single-PDF command-line interface."""

    typer.run(extract_one_pdf)


if __name__ == "__main__":
    app()
