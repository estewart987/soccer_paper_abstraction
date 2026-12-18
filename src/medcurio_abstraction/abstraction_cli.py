"""CLI for one-publication profile abstraction."""

from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from medcurio_abstraction.publication.publication_profile import (
    abstract_pdf,
    abstract_publication,
    load_extracted_document,
    write_profile,
    write_profile_markdown,
)

console = Console()


class AbstractionLevel(StrEnum):
    PUBLICATION_PROFILE = "publication-profile"
    RECRUITED_POPULATION = "recruited-population"
    STUDY_DESIGN = "study-design"


def abstract_one(
    input_file: Annotated[Path, typer.Argument(help="One PDF or extracted PDF JSON artifact")],
    output_dir: Annotated[
        Path, typer.Option("--output-dir", "-o", help="Directory for profile outputs")
    ] = Path("output/profiles"),
    level: Annotated[
        AbstractionLevel,
        typer.Option("--level", help="Information level to abstract"),
    ] = AbstractionLevel.PUBLICATION_PROFILE,
) -> None:
    """Abstract one PDF through the configured LiteLLM model."""

    if level == AbstractionLevel.STUDY_DESIGN:
        if input_file.suffix.lower() != ".pdf":
            raise typer.BadParameter("Study-design abstraction requires a PDF input")
        from medcurio_abstraction.study.study_design import abstract_pdf as abstract_design_pdf
        from medcurio_abstraction.study.study_design import write_profile as write_design
        from medcurio_abstraction.study.study_design import (
            write_profile_markdown as write_design_markdown,
        )
        from medcurio_abstraction.study.study_design import write_raw_response as write_design_raw
        from medcurio_abstraction.study.study_design import (
            write_unvalidated_response as write_unvalidated_design,
        )

        design_profile, response, validation_warnings = abstract_design_pdf(input_file)
        stem = input_file.stem
        json_path = output_dir / f"{stem}.study-design.json"
        markdown_path = output_dir / f"{stem}.study-design.md"
        raw_path = output_dir / f"{stem}.raw-response.txt"
        write_design_raw(response.raw_content or response.content, raw_path)
        if design_profile is None:
            write_unvalidated_design(response.content, validation_warnings, json_path)
        else:
            write_design(design_profile, json_path)
            write_design_markdown(design_profile, markdown_path)
        console.print(f"Model: {response.model}")
        console.print(f"Profile: {json_path.resolve()}")
        console.print(f"Review: {markdown_path.resolve()}")
        console.print(f"Raw response: {raw_path.resolve()}")
        console.print(f"Schema validation warnings: {len(validation_warnings)}")
        console.print("Evidence text matching: not run for direct PDF input")
        return

    if level == AbstractionLevel.RECRUITED_POPULATION:
        if input_file.suffix.lower() != ".pdf":
            raise typer.BadParameter("Recruited-population abstraction requires a PDF input")
        from medcurio_abstraction.population.recruited_population import (
            abstract_pdf as abstract_population_pdf,
        )
        from medcurio_abstraction.population.recruited_population import (
            write_profile as write_population,
        )
        from medcurio_abstraction.population.recruited_population import (
            write_profile_markdown as write_population_markdown,
        )
        from medcurio_abstraction.population.recruited_population import (
            write_raw_response,
            write_unvalidated_response,
        )

        population_profile, response, validation_warnings = abstract_population_pdf(input_file)
        stem = input_file.stem
        json_path = output_dir / f"{stem}.recruited-population.json"
        markdown_path = output_dir / f"{stem}.recruited-population.md"
        raw_path = output_dir / f"{stem}.raw-response.txt"
        write_raw_response(response.raw_content or response.content, raw_path)
        if population_profile is None:
            write_unvalidated_response(response.content, validation_warnings, json_path)
        else:
            write_population(population_profile, json_path)
            write_population_markdown(population_profile, markdown_path)
        console.print(f"Model: {response.model}")
        console.print(f"Profile: {json_path.resolve()}")
        console.print(f"Review: {markdown_path.resolve()}")
        console.print(f"Raw response: {raw_path.resolve()}")
        console.print(f"Schema validation warnings: {len(validation_warnings)}")
        console.print("Evidence text matching: not run for direct PDF input")
        return

    if input_file.suffix.lower() == ".pdf":
        profile, response = abstract_pdf(input_file)
        evidence_errors = None
        stem = input_file.stem
    else:
        document = load_extracted_document(input_file)
        profile, response, evidence_errors = abstract_publication(document)
        stem = input_file.name.removesuffix(".extracted.json")
    json_path = output_dir / f"{stem}.profile.json"
    markdown_path = output_dir / f"{stem}.profile.md"
    write_profile(profile, json_path)
    write_profile_markdown(profile, evidence_errors, markdown_path)
    console.print(f"Model: {response.model}")
    console.print(f"Profile: {json_path.resolve()}")
    console.print(f"Review: {markdown_path.resolve()}")
    if evidence_errors is None:
        console.print("Evidence text matching: not run for direct PDF input")
        return
    console.print(f"Evidence validation errors: {len(evidence_errors)}")
    if evidence_errors:
        raise typer.Exit(code=2)


def app() -> None:
    typer.run(abstract_one)


if __name__ == "__main__":
    app()
