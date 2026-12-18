"""Resumable sequential batch orchestration for extraction and abstraction."""

from __future__ import annotations

import csv
import hashlib
import json
import re
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from time import monotonic

from pydantic import BaseModel, ConfigDict

from medcurio_abstraction.analytics.analytic_population import (
    PROMPT_VERSION as ANALYTIC_POPULATION_PROMPT_VERSION,
)
from medcurio_abstraction.analytics.analytic_population import (
    SCHEMA_VERSION as ANALYTIC_POPULATION_SCHEMA_VERSION,
)
from medcurio_abstraction.analytics.analytic_population import (
    abstract_pdf as abstract_analytic_population_pdf,
)
from medcurio_abstraction.analytics.analytic_population import (
    write_profile as write_analytic_population_profile,
)
from medcurio_abstraction.analytics.analytic_population import (
    write_profile_markdown as write_analytic_population_markdown,
)
from medcurio_abstraction.analytics.analytic_population import (
    write_raw_response as write_analytic_population_raw_response,
)
from medcurio_abstraction.analytics.analytic_population import (
    write_unvalidated_response as write_unvalidated_analytic_population_response,
)
from medcurio_abstraction.analytics.analytic_study_design import (
    PROMPT_VERSION as ANALYTIC_DESIGN_PROMPT_VERSION,
)
from medcurio_abstraction.analytics.analytic_study_design import (
    SCHEMA_VERSION as ANALYTIC_DESIGN_SCHEMA_VERSION,
)
from medcurio_abstraction.analytics.analytic_study_design import (
    abstract_pdf as abstract_analytic_study_design_pdf,
)
from medcurio_abstraction.analytics.analytic_study_design import (
    write_profile as write_analytic_design_profile,
)
from medcurio_abstraction.analytics.analytic_study_design import (
    write_profile_markdown as write_analytic_design_markdown,
)
from medcurio_abstraction.analytics.analytic_study_design import (
    write_raw_response as write_analytic_design_raw_response,
)
from medcurio_abstraction.analytics.analytic_study_design import (
    write_unvalidated_response as write_unvalidated_analytic_design_response,
)
from medcurio_abstraction.exposure.exposure_assessment import (
    PROMPT_VERSION as EXPOSURE_PROMPT_VERSION,
)
from medcurio_abstraction.exposure.exposure_assessment import (
    SCHEMA_VERSION as EXPOSURE_SCHEMA_VERSION,
)
from medcurio_abstraction.exposure.exposure_assessment import (
    abstract_pdf as abstract_exposure_assessment_pdf,
)
from medcurio_abstraction.exposure.exposure_assessment import (
    write_profile as write_exposure_profile,
)
from medcurio_abstraction.exposure.exposure_assessment import (
    write_profile_markdown as write_exposure_markdown,
)
from medcurio_abstraction.exposure.exposure_assessment import (
    write_raw_response as write_exposure_raw_response,
)
from medcurio_abstraction.exposure.exposure_assessment import (
    write_unvalidated_response as write_unvalidated_exposure_response,
)
from medcurio_abstraction.exposure.exposure_outcome_results import (
    PROMPT_VERSION as EXPOSURE_OUTCOME_RESULTS_PROMPT_VERSION,
)
from medcurio_abstraction.exposure.exposure_outcome_results import (
    SCHEMA_VERSION as EXPOSURE_OUTCOME_RESULTS_SCHEMA_VERSION,
)
from medcurio_abstraction.exposure.exposure_outcome_results import (
    abstract_pdf as abstract_exposure_outcome_results_pdf,
)
from medcurio_abstraction.exposure.exposure_outcome_results import load_reference_packet
from medcurio_abstraction.exposure.exposure_outcome_results import (
    write_profile as write_exposure_outcome_results_profile,
)
from medcurio_abstraction.exposure.exposure_outcome_results import (
    write_profile_markdown as write_exposure_outcome_results_markdown,
)
from medcurio_abstraction.exposure.exposure_outcome_results import (
    write_raw_response as write_exposure_outcome_results_raw_response,
)
from medcurio_abstraction.exposure.exposure_outcome_results import (
    write_unvalidated_response as write_unvalidated_exposure_outcome_results_response,
)
from medcurio_abstraction.exposure.exposure_representation import (
    PROMPT_VERSION as EXPOSURE_REPRESENTATION_PROMPT_VERSION,
)
from medcurio_abstraction.exposure.exposure_representation import (
    SCHEMA_VERSION as EXPOSURE_REPRESENTATION_SCHEMA_VERSION,
)
from medcurio_abstraction.exposure.exposure_representation import (
    abstract_pdf as abstract_exposure_representation_pdf,
)
from medcurio_abstraction.exposure.exposure_representation import (
    write_profile as write_exposure_representation_profile,
)
from medcurio_abstraction.exposure.exposure_representation import (
    write_profile_markdown as write_exposure_representation_markdown,
)
from medcurio_abstraction.exposure.exposure_representation import (
    write_raw_response as write_exposure_representation_raw_response,
)
from medcurio_abstraction.exposure.exposure_representation import (
    write_unvalidated_response as write_unvalidated_exposure_representation_response,
)
from medcurio_abstraction.outcomes.outcome_assessment import (
    PROMPT_VERSION as OUTCOME_PROMPT_VERSION,
)
from medcurio_abstraction.outcomes.outcome_assessment import (
    SCHEMA_VERSION as OUTCOME_SCHEMA_VERSION,
)
from medcurio_abstraction.outcomes.outcome_assessment import (
    abstract_pdf as abstract_outcome_assessment_pdf,
)
from medcurio_abstraction.outcomes.outcome_assessment import write_profile as write_outcome_profile
from medcurio_abstraction.outcomes.outcome_assessment import (
    write_profile_markdown as write_outcome_markdown,
)
from medcurio_abstraction.outcomes.outcome_assessment import (
    write_raw_response as write_outcome_raw_response,
)
from medcurio_abstraction.outcomes.outcome_assessment import (
    write_unvalidated_response as write_unvalidated_outcome_response,
)
from medcurio_abstraction.outcomes.outcome_representation import (
    PROMPT_VERSION as OUTCOME_REPRESENTATION_PROMPT_VERSION,
)
from medcurio_abstraction.outcomes.outcome_representation import (
    SCHEMA_VERSION as OUTCOME_REPRESENTATION_SCHEMA_VERSION,
)
from medcurio_abstraction.outcomes.outcome_representation import (
    abstract_pdf as abstract_outcome_representation_pdf,
)
from medcurio_abstraction.outcomes.outcome_representation import (
    write_profile as write_outcome_representation_profile,
)
from medcurio_abstraction.outcomes.outcome_representation import (
    write_profile_markdown as write_outcome_representation_markdown,
)
from medcurio_abstraction.outcomes.outcome_representation import (
    write_raw_response as write_outcome_representation_raw_response,
)
from medcurio_abstraction.outcomes.outcome_representation import (
    write_unvalidated_response as write_unvalidated_outcome_representation_response,
)
from medcurio_abstraction.population.recruited_population import (
    PROMPT_VERSION as POPULATION_PROMPT_VERSION,
)
from medcurio_abstraction.population.recruited_population import (
    SCHEMA_VERSION as POPULATION_SCHEMA_VERSION,
)
from medcurio_abstraction.population.recruited_population import (
    abstract_pdf as abstract_recruited_population_pdf,
)
from medcurio_abstraction.population.recruited_population import (
    write_profile as write_population_profile,
)
from medcurio_abstraction.population.recruited_population import (
    write_profile_markdown as write_population_profile_markdown,
)
from medcurio_abstraction.population.recruited_population import (
    write_raw_response,
    write_unvalidated_response,
)
from medcurio_abstraction.publication.pdf_extractor import (
    extract_pdf,
    write_extraction,
    write_review_markdown,
)
from medcurio_abstraction.publication.publication_profile import (
    PROFILE_SCHEMA_VERSION,
    PROMPT_VERSION,
    abstract_pdf,
    write_profile,
    write_profile_markdown,
)
from medcurio_abstraction.study.study_design import PROMPT_VERSION as DESIGN_PROMPT_VERSION
from medcurio_abstraction.study.study_design import SCHEMA_VERSION as DESIGN_SCHEMA_VERSION
from medcurio_abstraction.study.study_design import abstract_pdf as abstract_study_design_pdf
from medcurio_abstraction.study.study_design import write_profile as write_design_profile
from medcurio_abstraction.study.study_design import write_profile_markdown as write_design_markdown
from medcurio_abstraction.study.study_design import write_raw_response as write_design_raw_response
from medcurio_abstraction.study.study_design import (
    write_unvalidated_response as write_unvalidated_design_response,
)


class BatchStage(StrEnum):
    EXTRACT = "extract"
    ABSTRACT = "abstract"
    RECRUITED_POPULATION = "recruited-population"
    STUDY_DESIGN = "study-design"
    EXPOSURE_ASSESSMENT = "exposure-assessment"
    OUTCOME_ASSESSMENT = "outcome-assessment"
    ANALYTIC_POPULATION = "analytic-population"
    ANALYTIC_STUDY_DESIGN = "analytic-study-design"
    EXPOSURE_REPRESENTATION = "exposure-representation"
    OUTCOME_REPRESENTATION = "outcome-representation"
    EXPOSURE_OUTCOME_RESULTS = "exposure-outcome-results"


class BatchStatus(StrEnum):
    COMPLETED = "completed"
    SKIPPED = "skipped"
    FAILED = "failed"


class BatchRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_file: str
    source_path: str
    source_sha256: str
    stage: BatchStage
    status: BatchStatus
    output_file: str | None = None
    metadata_file: str | None = None
    raw_response_file: str | None = None
    started_at_utc: str
    completed_at_utc: str
    duration_seconds: float
    extraction_schema_version: str | None = None
    profile_schema_version: str | None = None
    prompt_version: str | None = None
    model: str | None = None
    page_count: int | None = None
    pages_needing_ocr: list[int] | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    response_json_repaired: bool = False
    evidence_validation_error_count: int | None = None
    schema_validation_warning_count: int | None = None
    error_type: str | None = None
    error_message: str | None = None


class BatchManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    manifest_version: str = "1.0"
    stage: BatchStage
    input_directory: str
    output_root: str
    model: str | None
    prompt_version: str | None
    updated_at_utc: str
    records: list[BatchRecord]


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_slug(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-").lower()
    return slug or "model"


def _atomic_json(path: Path, value: BaseModel) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(f"{path.suffix}.tmp")
    temporary.write_text(
        json.dumps(value.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def _write_manifest(manifest: BatchManifest, json_path: Path, csv_path: Path) -> None:
    manifest.updated_at_utc = _now()
    _atomic_json(json_path, manifest)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = csv_path.with_suffix(f"{csv_path.suffix}.tmp")
    fieldnames = list(BatchRecord.model_fields)
    with temporary.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        for record in manifest.records:
            row = record.model_dump(mode="json")
            row["pages_needing_ocr"] = ", ".join(
                str(page) for page in (record.pages_needing_ocr or [])
            )
            writer.writerow(row)
    temporary.replace(csv_path)


def _load_manifest(
    path: Path,
    *,
    stage: BatchStage,
    input_directory: Path,
    output_root: Path,
    model: str | None,
    prompt_version: str | None = None,
) -> BatchManifest:
    if path.is_file():
        manifest = BatchManifest.model_validate_json(path.read_text(encoding="utf-8"))
        if manifest.stage != stage:
            raise ValueError(f"Manifest stage mismatch: {path}")
        manifest.prompt_version = prompt_version
        return manifest
    return BatchManifest(
        stage=stage,
        input_directory=str(input_directory.resolve()),
        output_root=str(output_root.resolve()),
        model=model,
        prompt_version=prompt_version,
        updated_at_utc=_now(),
        records=[],
    )


def _matching_completed_record(
    manifest: BatchManifest,
    *,
    source_path: Path,
    source_sha256: str,
    output_file: Path,
    model: str | None,
    prompt_version: str | None,
) -> BatchRecord | None:
    for record in reversed(manifest.records):
        if (
            record.source_path == str(source_path.resolve())
            and record.source_sha256 == source_sha256
            and record.status in {BatchStatus.COMPLETED, BatchStatus.SKIPPED}
            and record.model == model
            and record.prompt_version == prompt_version
            and output_file.is_file()
        ):
            return record
    return None


def _pdfs(
    input_directory: Path,
    only: str | None = None,
    exclude: tuple[str, ...] = (),
) -> list[Path]:
    directory = input_directory.expanduser().resolve()
    if not directory.is_dir():
        raise NotADirectoryError(f"Input directory not found: {directory}")
    pdfs = sorted(
        (path for path in directory.iterdir() if path.is_file() and path.suffix.lower() == ".pdf"),
        key=lambda path: path.name.casefold(),
    )
    if only is None:
        excluded = set(exclude)
        return [path for path in pdfs if path.name not in excluded and path.stem not in excluded]
    matches = [path for path in pdfs if path.name == only or path.stem == only]
    if not matches:
        raise FileNotFoundError(f"No PDF named {only!r} in {directory}")
    return matches


def run_extraction_batch(
    input_directory: Path, output_root: Path, *, force: bool = False
) -> BatchManifest:
    """Extract every top-level PDF sequentially, checkpointing after each file."""

    output_root = output_root.expanduser().resolve()
    manifest_path = output_root / "manifests" / "extraction.manifest.json"
    manifest_csv = output_root / "manifests" / "extraction.manifest.csv"
    manifest = _load_manifest(
        manifest_path,
        stage=BatchStage.EXTRACT,
        input_directory=input_directory,
        output_root=output_root,
        model=None,
    )

    for pdf_path in _pdfs(input_directory):
        started_at = _now()
        timer = monotonic()
        source_hash = _sha256(pdf_path)
        output_path = output_root / "extracted" / f"{pdf_path.stem}.extracted.json"
        review_path = output_root / "extracted" / f"{pdf_path.stem}.extracted.md"
        previous = _matching_completed_record(
            manifest,
            source_path=pdf_path,
            source_sha256=source_hash,
            output_file=output_path,
            model=None,
            prompt_version=None,
        )
        if previous and not force:
            record = previous.model_copy(
                update={
                    "status": BatchStatus.SKIPPED,
                    "started_at_utc": started_at,
                    "completed_at_utc": _now(),
                    "duration_seconds": round(monotonic() - timer, 3),
                }
            )
        else:
            try:
                document = extract_pdf(pdf_path)
                write_extraction(document, output_path)
                write_review_markdown(document, review_path)
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.EXTRACT,
                    status=BatchStatus.COMPLETED,
                    output_file=str(output_path),
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    extraction_schema_version=document.schema_version,
                    page_count=document.page_count,
                    pages_needing_ocr=document.pages_needing_ocr,
                )
            except Exception as error:  # noqa: BLE001 - batch must continue per file
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.EXTRACT,
                    status=BatchStatus.FAILED,
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    error_type=type(error).__name__,
                    error_message=str(error),
                )
        manifest.records.append(record)
        _write_manifest(manifest, manifest_path, manifest_csv)
    return manifest


def run_abstraction_batch(
    input_directory: Path, output_root: Path, *, force: bool = False
) -> BatchManifest:
    """Abstract original PDFs sequentially using the configured LiteLLM model."""

    from medcurio_abstraction.llm import LiteLLMClient

    output_root = output_root.expanduser().resolve()
    client = LiteLLMClient()
    model = client.settings.model
    model_slug = _safe_slug(model)
    profile_dir = output_root / "profiles" / model_slug / PROMPT_VERSION
    manifest_path = output_root / "manifests" / f"abstraction.{model_slug}.manifest.json"
    manifest_csv = output_root / "manifests" / f"abstraction.{model_slug}.manifest.csv"
    manifest = _load_manifest(
        manifest_path,
        stage=BatchStage.ABSTRACT,
        input_directory=input_directory,
        output_root=output_root,
        model=model,
        prompt_version=PROMPT_VERSION,
    )

    for pdf_path in _pdfs(input_directory):
        started_at = _now()
        timer = monotonic()
        source_hash = _sha256(pdf_path)
        profile_path = profile_dir / f"{pdf_path.stem}.profile.json"
        review_path = profile_dir / f"{pdf_path.stem}.profile.md"
        metadata_path = profile_dir / f"{pdf_path.stem}.metadata.json"
        previous = _matching_completed_record(
            manifest,
            source_path=pdf_path,
            source_sha256=source_hash,
            output_file=profile_path,
            model=model,
            prompt_version=PROMPT_VERSION,
        )
        if previous and not force:
            record = previous.model_copy(
                update={
                    "status": BatchStatus.SKIPPED,
                    "started_at_utc": started_at,
                    "completed_at_utc": _now(),
                    "duration_seconds": round(monotonic() - timer, 3),
                }
            )
        else:
            try:
                profile, response = abstract_pdf(pdf_path, client)
                write_profile(profile, profile_path)
                write_profile_markdown(profile, None, review_path)
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.ABSTRACT,
                    status=BatchStatus.COMPLETED,
                    output_file=str(profile_path),
                    metadata_file=str(metadata_path),
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    profile_schema_version=PROFILE_SCHEMA_VERSION,
                    prompt_version=PROMPT_VERSION,
                    model=model,
                    prompt_tokens=response.prompt_tokens,
                    completion_tokens=response.completion_tokens,
                    total_tokens=response.total_tokens,
                    response_json_repaired=response.json_repaired,
                    evidence_validation_error_count=None,
                )
                _atomic_json(metadata_path, record)
            except Exception as error:  # noqa: BLE001 - batch must continue per file
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.ABSTRACT,
                    status=BatchStatus.FAILED,
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    profile_schema_version=PROFILE_SCHEMA_VERSION,
                    prompt_version=PROMPT_VERSION,
                    model=model,
                    error_type=type(error).__name__,
                    error_message=str(error),
                )
        manifest.records.append(record)
        _write_manifest(manifest, manifest_path, manifest_csv)
    return manifest


def run_recruited_population_batch(
    input_directory: Path,
    output_root: Path,
    *,
    force: bool = False,
    only: str | None = None,
) -> BatchManifest:
    """Abstract recruited populations sequentially from original PDFs."""

    from medcurio_abstraction.llm import LiteLLMClient

    output_root = output_root.expanduser().resolve()
    client = LiteLLMClient()
    model = client.settings.model
    model_slug = _safe_slug(model)
    profile_dir = output_root / "recruited_populations" / model_slug / POPULATION_PROMPT_VERSION
    manifest_stem = f"recruited-population.{model_slug}"
    manifest_path = output_root / "manifests" / f"{manifest_stem}.manifest.json"
    manifest_csv = output_root / "manifests" / f"{manifest_stem}.manifest.csv"
    manifest = _load_manifest(
        manifest_path,
        stage=BatchStage.RECRUITED_POPULATION,
        input_directory=input_directory,
        output_root=output_root,
        model=model,
        prompt_version=POPULATION_PROMPT_VERSION,
    )

    for pdf_path in _pdfs(input_directory, only=only):
        started_at = _now()
        timer = monotonic()
        source_hash = _sha256(pdf_path)
        profile_path = profile_dir / f"{pdf_path.stem}.recruited-population.json"
        review_path = profile_dir / f"{pdf_path.stem}.recruited-population.md"
        metadata_path = profile_dir / f"{pdf_path.stem}.metadata.json"
        raw_response_path = profile_dir / f"{pdf_path.stem}.raw-response.txt"
        previous = _matching_completed_record(
            manifest,
            source_path=pdf_path,
            source_sha256=source_hash,
            output_file=profile_path,
            model=model,
            prompt_version=POPULATION_PROMPT_VERSION,
        )
        if previous and not force:
            record = previous.model_copy(
                update={
                    "status": BatchStatus.SKIPPED,
                    "started_at_utc": started_at,
                    "completed_at_utc": _now(),
                    "duration_seconds": round(monotonic() - timer, 3),
                }
            )
        else:
            try:
                profile, response, validation_warnings = abstract_recruited_population_pdf(
                    pdf_path, client
                )
                write_raw_response(response.raw_content or response.content, raw_response_path)
                if profile is None:
                    write_unvalidated_response(response.content, validation_warnings, profile_path)
                else:
                    write_population_profile(profile, profile_path)
                    write_population_profile_markdown(profile, review_path)
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.RECRUITED_POPULATION,
                    status=BatchStatus.COMPLETED,
                    output_file=str(profile_path),
                    metadata_file=str(metadata_path),
                    raw_response_file=str(raw_response_path),
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    profile_schema_version=POPULATION_SCHEMA_VERSION,
                    prompt_version=POPULATION_PROMPT_VERSION,
                    model=model,
                    prompt_tokens=response.prompt_tokens,
                    completion_tokens=response.completion_tokens,
                    total_tokens=response.total_tokens,
                    response_json_repaired=response.json_repaired,
                    evidence_validation_error_count=None,
                    schema_validation_warning_count=len(validation_warnings),
                    error_type="SchemaValidationWarning" if validation_warnings else None,
                    error_message="; ".join(validation_warnings) if validation_warnings else None,
                )
                _atomic_json(metadata_path, record)
            except Exception as error:  # noqa: BLE001 - batch must continue per file
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.RECRUITED_POPULATION,
                    status=BatchStatus.FAILED,
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    profile_schema_version=POPULATION_SCHEMA_VERSION,
                    prompt_version=POPULATION_PROMPT_VERSION,
                    model=model,
                    error_type=type(error).__name__,
                    error_message=str(error),
                )
        manifest.records.append(record)
        _write_manifest(manifest, manifest_path, manifest_csv)
    return manifest


def run_study_design_batch(
    input_directory: Path,
    output_root: Path,
    *,
    force: bool = False,
    only: str | None = None,
) -> BatchManifest:
    """Abstract Form 3 sequentially from original PDFs."""

    from medcurio_abstraction.llm import LiteLLMClient

    output_root = output_root.expanduser().resolve()
    client = LiteLLMClient()
    model = client.settings.model
    model_slug = _safe_slug(model)
    profile_dir = output_root / "study_designs" / model_slug / DESIGN_PROMPT_VERSION
    manifest_stem = f"study-design.{model_slug}"
    manifest_path = output_root / "manifests" / f"{manifest_stem}.manifest.json"
    manifest_csv = output_root / "manifests" / f"{manifest_stem}.manifest.csv"
    manifest = _load_manifest(
        manifest_path,
        stage=BatchStage.STUDY_DESIGN,
        input_directory=input_directory,
        output_root=output_root,
        model=model,
        prompt_version=DESIGN_PROMPT_VERSION,
    )

    for pdf_path in _pdfs(input_directory, only=only):
        started_at = _now()
        timer = monotonic()
        source_hash = _sha256(pdf_path)
        profile_path = profile_dir / f"{pdf_path.stem}.study-design.json"
        review_path = profile_dir / f"{pdf_path.stem}.study-design.md"
        metadata_path = profile_dir / f"{pdf_path.stem}.metadata.json"
        raw_response_path = profile_dir / f"{pdf_path.stem}.raw-response.txt"
        previous = _matching_completed_record(
            manifest,
            source_path=pdf_path,
            source_sha256=source_hash,
            output_file=profile_path,
            model=model,
            prompt_version=DESIGN_PROMPT_VERSION,
        )
        if previous and not force:
            record = previous.model_copy(
                update={
                    "status": BatchStatus.SKIPPED,
                    "started_at_utc": started_at,
                    "completed_at_utc": _now(),
                    "duration_seconds": round(monotonic() - timer, 3),
                }
            )
        else:
            try:
                profile, response, validation_warnings = abstract_study_design_pdf(pdf_path, client)
                write_design_raw_response(
                    response.raw_content or response.content, raw_response_path
                )
                if profile is None:
                    write_unvalidated_design_response(
                        response.content, validation_warnings, profile_path
                    )
                else:
                    write_design_profile(profile, profile_path)
                    write_design_markdown(profile, review_path)
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.STUDY_DESIGN,
                    status=BatchStatus.COMPLETED,
                    output_file=str(profile_path),
                    metadata_file=str(metadata_path),
                    raw_response_file=str(raw_response_path),
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    profile_schema_version=DESIGN_SCHEMA_VERSION,
                    prompt_version=DESIGN_PROMPT_VERSION,
                    model=model,
                    prompt_tokens=response.prompt_tokens,
                    completion_tokens=response.completion_tokens,
                    total_tokens=response.total_tokens,
                    response_json_repaired=response.json_repaired,
                    schema_validation_warning_count=len(validation_warnings),
                    error_type="SchemaValidationWarning" if validation_warnings else None,
                    error_message="; ".join(validation_warnings) if validation_warnings else None,
                )
                _atomic_json(metadata_path, record)
            except Exception as error:  # noqa: BLE001 - batch must continue per file
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.STUDY_DESIGN,
                    status=BatchStatus.FAILED,
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    profile_schema_version=DESIGN_SCHEMA_VERSION,
                    prompt_version=DESIGN_PROMPT_VERSION,
                    model=model,
                    error_type=type(error).__name__,
                    error_message=str(error),
                )
        manifest.records.append(record)
        _write_manifest(manifest, manifest_path, manifest_csv)
    return manifest


def run_exposure_assessment_batch(
    input_directory: Path,
    output_root: Path,
    *,
    force: bool = False,
    only: str | None = None,
) -> BatchManifest:
    """Abstract Form 4 sequentially from original PDFs."""

    from medcurio_abstraction.llm import LiteLLMClient

    output_root = output_root.expanduser().resolve()
    client = LiteLLMClient()
    model = client.settings.model
    model_slug = _safe_slug(model)
    profile_dir = output_root / "exposure_assessments" / model_slug / EXPOSURE_PROMPT_VERSION
    manifest_stem = f"exposure-assessment.{model_slug}"
    manifest_path = output_root / "manifests" / f"{manifest_stem}.manifest.json"
    manifest_csv = output_root / "manifests" / f"{manifest_stem}.manifest.csv"
    manifest = _load_manifest(
        manifest_path,
        stage=BatchStage.EXPOSURE_ASSESSMENT,
        input_directory=input_directory,
        output_root=output_root,
        model=model,
        prompt_version=EXPOSURE_PROMPT_VERSION,
    )

    for pdf_path in _pdfs(input_directory, only=only):
        started_at = _now()
        timer = monotonic()
        source_hash = _sha256(pdf_path)
        profile_path = profile_dir / f"{pdf_path.stem}.exposure-assessment.json"
        review_path = profile_dir / f"{pdf_path.stem}.exposure-assessment.md"
        metadata_path = profile_dir / f"{pdf_path.stem}.metadata.json"
        raw_response_path = profile_dir / f"{pdf_path.stem}.raw-response.txt"
        previous = _matching_completed_record(
            manifest,
            source_path=pdf_path,
            source_sha256=source_hash,
            output_file=profile_path,
            model=model,
            prompt_version=EXPOSURE_PROMPT_VERSION,
        )
        if previous and not force:
            record = previous.model_copy(
                update={
                    "status": BatchStatus.SKIPPED,
                    "started_at_utc": started_at,
                    "completed_at_utc": _now(),
                    "duration_seconds": round(monotonic() - timer, 3),
                }
            )
        else:
            try:
                profile, response, validation_warnings = abstract_exposure_assessment_pdf(
                    pdf_path, client
                )
                write_exposure_raw_response(
                    response.raw_content or response.content, raw_response_path
                )
                if profile is None:
                    write_unvalidated_exposure_response(
                        response.content, validation_warnings, profile_path
                    )
                else:
                    write_exposure_profile(profile, profile_path)
                    write_exposure_markdown(profile, review_path)
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.EXPOSURE_ASSESSMENT,
                    status=BatchStatus.COMPLETED,
                    output_file=str(profile_path),
                    metadata_file=str(metadata_path),
                    raw_response_file=str(raw_response_path),
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    profile_schema_version=EXPOSURE_SCHEMA_VERSION,
                    prompt_version=EXPOSURE_PROMPT_VERSION,
                    model=model,
                    prompt_tokens=response.prompt_tokens,
                    completion_tokens=response.completion_tokens,
                    total_tokens=response.total_tokens,
                    response_json_repaired=response.json_repaired,
                    schema_validation_warning_count=len(validation_warnings),
                    error_type="SchemaValidationWarning" if validation_warnings else None,
                    error_message="; ".join(validation_warnings) if validation_warnings else None,
                )
                _atomic_json(metadata_path, record)
            except Exception as error:  # noqa: BLE001 - batch must continue per file
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.EXPOSURE_ASSESSMENT,
                    status=BatchStatus.FAILED,
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    profile_schema_version=EXPOSURE_SCHEMA_VERSION,
                    prompt_version=EXPOSURE_PROMPT_VERSION,
                    model=model,
                    error_type=type(error).__name__,
                    error_message=str(error),
                )
        manifest.records.append(record)
        _write_manifest(manifest, manifest_path, manifest_csv)
    return manifest


def run_outcome_assessment_batch(
    input_directory: Path,
    output_root: Path,
    *,
    force: bool = False,
    only: str | None = None,
) -> BatchManifest:
    """Abstract Form 5 sequentially from original PDFs."""

    from medcurio_abstraction.llm import LiteLLMClient

    output_root = output_root.expanduser().resolve()
    client = LiteLLMClient()
    model = client.settings.model
    model_slug = _safe_slug(model)
    profile_dir = output_root / "outcome_assessments" / model_slug / OUTCOME_PROMPT_VERSION
    manifest_stem = f"outcome-assessment.{model_slug}"
    manifest_path = output_root / "manifests" / f"{manifest_stem}.manifest.json"
    manifest_csv = output_root / "manifests" / f"{manifest_stem}.manifest.csv"
    manifest = _load_manifest(
        manifest_path,
        stage=BatchStage.OUTCOME_ASSESSMENT,
        input_directory=input_directory,
        output_root=output_root,
        model=model,
        prompt_version=OUTCOME_PROMPT_VERSION,
    )

    for pdf_path in _pdfs(input_directory, only=only):
        started_at = _now()
        timer = monotonic()
        source_hash = _sha256(pdf_path)
        profile_path = profile_dir / f"{pdf_path.stem}.outcome-assessment.json"
        review_path = profile_dir / f"{pdf_path.stem}.outcome-assessment.md"
        metadata_path = profile_dir / f"{pdf_path.stem}.metadata.json"
        raw_response_path = profile_dir / f"{pdf_path.stem}.raw-response.txt"
        previous = _matching_completed_record(
            manifest,
            source_path=pdf_path,
            source_sha256=source_hash,
            output_file=profile_path,
            model=model,
            prompt_version=OUTCOME_PROMPT_VERSION,
        )
        if previous and not force:
            record = previous.model_copy(
                update={
                    "status": BatchStatus.SKIPPED,
                    "started_at_utc": started_at,
                    "completed_at_utc": _now(),
                    "duration_seconds": round(monotonic() - timer, 3),
                }
            )
        else:
            try:
                profile, response, validation_warnings = abstract_outcome_assessment_pdf(
                    pdf_path, client
                )
                write_outcome_raw_response(
                    response.raw_content or response.content, raw_response_path
                )
                if profile is None:
                    write_unvalidated_outcome_response(
                        response.content, validation_warnings, profile_path
                    )
                else:
                    write_outcome_profile(profile, profile_path)
                    write_outcome_markdown(profile, review_path)
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.OUTCOME_ASSESSMENT,
                    status=BatchStatus.COMPLETED,
                    output_file=str(profile_path),
                    metadata_file=str(metadata_path),
                    raw_response_file=str(raw_response_path),
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    profile_schema_version=OUTCOME_SCHEMA_VERSION,
                    prompt_version=OUTCOME_PROMPT_VERSION,
                    model=model,
                    prompt_tokens=response.prompt_tokens,
                    completion_tokens=response.completion_tokens,
                    total_tokens=response.total_tokens,
                    response_json_repaired=response.json_repaired,
                    schema_validation_warning_count=len(validation_warnings),
                    error_type="SchemaValidationWarning" if validation_warnings else None,
                    error_message="; ".join(validation_warnings) if validation_warnings else None,
                )
                _atomic_json(metadata_path, record)
            except Exception as error:  # noqa: BLE001 - batch must continue per file
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.OUTCOME_ASSESSMENT,
                    status=BatchStatus.FAILED,
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    profile_schema_version=OUTCOME_SCHEMA_VERSION,
                    prompt_version=OUTCOME_PROMPT_VERSION,
                    model=model,
                    error_type=type(error).__name__,
                    error_message=str(error),
                )
        manifest.records.append(record)
        _write_manifest(manifest, manifest_path, manifest_csv)
    return manifest


def run_analytic_population_batch(
    input_directory: Path,
    output_root: Path,
    *,
    force: bool = False,
    only: str | None = None,
) -> BatchManifest:
    """Abstract Form 6 sequentially from original PDFs."""

    from medcurio_abstraction.llm import LiteLLMClient

    output_root = output_root.expanduser().resolve()
    client = LiteLLMClient()
    model = client.settings.model
    model_slug = _safe_slug(model)
    profile_dir = (
        output_root / "analytic_populations" / model_slug / ANALYTIC_POPULATION_PROMPT_VERSION
    )
    manifest_stem = f"analytic-population.{model_slug}"
    manifest_path = output_root / "manifests" / f"{manifest_stem}.manifest.json"
    manifest_csv = output_root / "manifests" / f"{manifest_stem}.manifest.csv"
    manifest = _load_manifest(
        manifest_path,
        stage=BatchStage.ANALYTIC_POPULATION,
        input_directory=input_directory,
        output_root=output_root,
        model=model,
        prompt_version=ANALYTIC_POPULATION_PROMPT_VERSION,
    )

    for pdf_path in _pdfs(input_directory, only=only):
        started_at = _now()
        timer = monotonic()
        source_hash = _sha256(pdf_path)
        profile_path = profile_dir / f"{pdf_path.stem}.analytic-population.json"
        review_path = profile_dir / f"{pdf_path.stem}.analytic-population.md"
        metadata_path = profile_dir / f"{pdf_path.stem}.metadata.json"
        raw_response_path = profile_dir / f"{pdf_path.stem}.raw-response.txt"
        previous = _matching_completed_record(
            manifest,
            source_path=pdf_path,
            source_sha256=source_hash,
            output_file=profile_path,
            model=model,
            prompt_version=ANALYTIC_POPULATION_PROMPT_VERSION,
        )
        if previous and not force:
            record = previous.model_copy(
                update={
                    "status": BatchStatus.SKIPPED,
                    "started_at_utc": started_at,
                    "completed_at_utc": _now(),
                    "duration_seconds": round(monotonic() - timer, 3),
                }
            )
        else:
            try:
                profile, response, validation_warnings = abstract_analytic_population_pdf(
                    pdf_path, client
                )
                write_analytic_population_raw_response(
                    response.raw_content or response.content, raw_response_path
                )
                if profile is None:
                    write_unvalidated_analytic_population_response(
                        response.content, validation_warnings, profile_path
                    )
                else:
                    write_analytic_population_profile(profile, profile_path)
                    write_analytic_population_markdown(profile, review_path)
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.ANALYTIC_POPULATION,
                    status=BatchStatus.COMPLETED,
                    output_file=str(profile_path),
                    metadata_file=str(metadata_path),
                    raw_response_file=str(raw_response_path),
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    profile_schema_version=ANALYTIC_POPULATION_SCHEMA_VERSION,
                    prompt_version=ANALYTIC_POPULATION_PROMPT_VERSION,
                    model=model,
                    prompt_tokens=response.prompt_tokens,
                    completion_tokens=response.completion_tokens,
                    total_tokens=response.total_tokens,
                    response_json_repaired=response.json_repaired,
                    schema_validation_warning_count=len(validation_warnings),
                    error_type="SchemaValidationWarning" if validation_warnings else None,
                    error_message="; ".join(validation_warnings) if validation_warnings else None,
                )
                _atomic_json(metadata_path, record)
            except Exception as error:  # noqa: BLE001 - batch must continue per file
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.ANALYTIC_POPULATION,
                    status=BatchStatus.FAILED,
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    profile_schema_version=ANALYTIC_POPULATION_SCHEMA_VERSION,
                    prompt_version=ANALYTIC_POPULATION_PROMPT_VERSION,
                    model=model,
                    error_type=type(error).__name__,
                    error_message=str(error),
                )
        manifest.records.append(record)
        _write_manifest(manifest, manifest_path, manifest_csv)
    return manifest


def run_analytic_study_design_batch(
    input_directory: Path,
    output_root: Path,
    *,
    force: bool = False,
    only: str | None = None,
) -> BatchManifest:
    """Abstract Form 7 sequentially from original PDFs."""

    from medcurio_abstraction.llm import LiteLLMClient

    output_root = output_root.expanduser().resolve()
    client = LiteLLMClient()
    model = client.settings.model
    model_slug = _safe_slug(model)
    profile_dir = (
        output_root / "analytic_study_designs" / model_slug / ANALYTIC_DESIGN_PROMPT_VERSION
    )
    manifest_stem = f"analytic-study-design.{model_slug}"
    manifest_path = output_root / "manifests" / f"{manifest_stem}.manifest.json"
    manifest_csv = output_root / "manifests" / f"{manifest_stem}.manifest.csv"
    manifest = _load_manifest(
        manifest_path,
        stage=BatchStage.ANALYTIC_STUDY_DESIGN,
        input_directory=input_directory,
        output_root=output_root,
        model=model,
        prompt_version=ANALYTIC_DESIGN_PROMPT_VERSION,
    )

    for pdf_path in _pdfs(input_directory, only=only):
        started_at = _now()
        timer = monotonic()
        source_hash = _sha256(pdf_path)
        profile_path = profile_dir / f"{pdf_path.stem}.analytic-study-design.json"
        review_path = profile_dir / f"{pdf_path.stem}.analytic-study-design.md"
        metadata_path = profile_dir / f"{pdf_path.stem}.metadata.json"
        raw_response_path = profile_dir / f"{pdf_path.stem}.raw-response.txt"
        previous = _matching_completed_record(
            manifest,
            source_path=pdf_path,
            source_sha256=source_hash,
            output_file=profile_path,
            model=model,
            prompt_version=ANALYTIC_DESIGN_PROMPT_VERSION,
        )
        if previous and not force:
            record = previous.model_copy(
                update={
                    "status": BatchStatus.SKIPPED,
                    "started_at_utc": started_at,
                    "completed_at_utc": _now(),
                    "duration_seconds": round(monotonic() - timer, 3),
                }
            )
        else:
            try:
                profile, response, validation_warnings = abstract_analytic_study_design_pdf(
                    pdf_path, client
                )
                write_analytic_design_raw_response(
                    response.raw_content or response.content, raw_response_path
                )
                if profile is None:
                    write_unvalidated_analytic_design_response(
                        response.content, validation_warnings, profile_path
                    )
                else:
                    write_analytic_design_profile(profile, profile_path)
                    write_analytic_design_markdown(profile, review_path)
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.ANALYTIC_STUDY_DESIGN,
                    status=BatchStatus.COMPLETED,
                    output_file=str(profile_path),
                    metadata_file=str(metadata_path),
                    raw_response_file=str(raw_response_path),
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    profile_schema_version=ANALYTIC_DESIGN_SCHEMA_VERSION,
                    prompt_version=ANALYTIC_DESIGN_PROMPT_VERSION,
                    model=model,
                    prompt_tokens=response.prompt_tokens,
                    completion_tokens=response.completion_tokens,
                    total_tokens=response.total_tokens,
                    response_json_repaired=response.json_repaired,
                    schema_validation_warning_count=len(validation_warnings),
                    error_type="SchemaValidationWarning" if validation_warnings else None,
                    error_message="; ".join(validation_warnings) if validation_warnings else None,
                )
                _atomic_json(metadata_path, record)
            except Exception as error:  # noqa: BLE001 - batch must continue per file
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.ANALYTIC_STUDY_DESIGN,
                    status=BatchStatus.FAILED,
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    profile_schema_version=ANALYTIC_DESIGN_SCHEMA_VERSION,
                    prompt_version=ANALYTIC_DESIGN_PROMPT_VERSION,
                    model=model,
                    error_type=type(error).__name__,
                    error_message=str(error),
                )
        manifest.records.append(record)
        _write_manifest(manifest, manifest_path, manifest_csv)
    return manifest


def run_exposure_representation_batch(
    input_directory: Path,
    output_root: Path,
    *,
    force: bool = False,
    only: str | None = None,
) -> BatchManifest:
    """Abstract Form 8 sequentially from original PDFs."""

    from medcurio_abstraction.llm import LiteLLMClient

    output_root = output_root.expanduser().resolve()
    client = LiteLLMClient()
    model = client.settings.model
    model_slug = _safe_slug(model)
    profile_dir = (
        output_root
        / "exposure_representations"
        / model_slug
        / EXPOSURE_REPRESENTATION_PROMPT_VERSION
    )
    manifest_stem = f"exposure-representation.{model_slug}"
    manifest_path = output_root / "manifests" / f"{manifest_stem}.manifest.json"
    manifest_csv = output_root / "manifests" / f"{manifest_stem}.manifest.csv"
    manifest = _load_manifest(
        manifest_path,
        stage=BatchStage.EXPOSURE_REPRESENTATION,
        input_directory=input_directory,
        output_root=output_root,
        model=model,
        prompt_version=EXPOSURE_REPRESENTATION_PROMPT_VERSION,
    )

    for pdf_path in _pdfs(input_directory, only=only):
        started_at = _now()
        timer = monotonic()
        source_hash = _sha256(pdf_path)
        profile_path = profile_dir / f"{pdf_path.stem}.exposure-representation.json"
        review_path = profile_dir / f"{pdf_path.stem}.exposure-representation.md"
        metadata_path = profile_dir / f"{pdf_path.stem}.metadata.json"
        raw_response_path = profile_dir / f"{pdf_path.stem}.raw-response.txt"
        previous = _matching_completed_record(
            manifest,
            source_path=pdf_path,
            source_sha256=source_hash,
            output_file=profile_path,
            model=model,
            prompt_version=EXPOSURE_REPRESENTATION_PROMPT_VERSION,
        )
        if previous and not force:
            record = previous.model_copy(
                update={
                    "status": BatchStatus.SKIPPED,
                    "started_at_utc": started_at,
                    "completed_at_utc": _now(),
                    "duration_seconds": round(monotonic() - timer, 3),
                }
            )
        else:
            try:
                profile, response, validation_warnings = abstract_exposure_representation_pdf(
                    pdf_path, client
                )
                write_exposure_representation_raw_response(
                    response.raw_content or response.content, raw_response_path
                )
                if profile is None:
                    write_unvalidated_exposure_representation_response(
                        response.content, validation_warnings, profile_path
                    )
                else:
                    write_exposure_representation_profile(profile, profile_path)
                    write_exposure_representation_markdown(profile, review_path)
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.EXPOSURE_REPRESENTATION,
                    status=BatchStatus.COMPLETED,
                    output_file=str(profile_path),
                    metadata_file=str(metadata_path),
                    raw_response_file=str(raw_response_path),
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    profile_schema_version=EXPOSURE_REPRESENTATION_SCHEMA_VERSION,
                    prompt_version=EXPOSURE_REPRESENTATION_PROMPT_VERSION,
                    model=model,
                    prompt_tokens=response.prompt_tokens,
                    completion_tokens=response.completion_tokens,
                    total_tokens=response.total_tokens,
                    response_json_repaired=response.json_repaired,
                    schema_validation_warning_count=len(validation_warnings),
                    error_type="SchemaValidationWarning" if validation_warnings else None,
                    error_message="; ".join(validation_warnings) if validation_warnings else None,
                )
                _atomic_json(metadata_path, record)
            except Exception as error:  # noqa: BLE001 - batch must continue per file
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.EXPOSURE_REPRESENTATION,
                    status=BatchStatus.FAILED,
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    profile_schema_version=EXPOSURE_REPRESENTATION_SCHEMA_VERSION,
                    prompt_version=EXPOSURE_REPRESENTATION_PROMPT_VERSION,
                    model=model,
                    error_type=type(error).__name__,
                    error_message=str(error),
                )
        manifest.records.append(record)
        _write_manifest(manifest, manifest_path, manifest_csv)
    return manifest


def run_outcome_representation_batch(
    input_directory: Path,
    output_root: Path,
    *,
    force: bool = False,
    only: str | None = None,
) -> BatchManifest:
    """Abstract Form 9 sequentially from original PDFs."""

    from medcurio_abstraction.llm import LiteLLMClient

    output_root = output_root.expanduser().resolve()
    client = LiteLLMClient()
    model = client.settings.model
    model_slug = _safe_slug(model)
    profile_dir = (
        output_root / "outcome_representations" / model_slug / OUTCOME_REPRESENTATION_PROMPT_VERSION
    )
    manifest_stem = f"outcome-representation.{model_slug}"
    manifest_path = output_root / "manifests" / f"{manifest_stem}.manifest.json"
    manifest_csv = output_root / "manifests" / f"{manifest_stem}.manifest.csv"
    manifest = _load_manifest(
        manifest_path,
        stage=BatchStage.OUTCOME_REPRESENTATION,
        input_directory=input_directory,
        output_root=output_root,
        model=model,
        prompt_version=OUTCOME_REPRESENTATION_PROMPT_VERSION,
    )

    for pdf_path in _pdfs(input_directory, only=only):
        started_at = _now()
        timer = monotonic()
        source_hash = _sha256(pdf_path)
        profile_path = profile_dir / f"{pdf_path.stem}.outcome-representation.json"
        review_path = profile_dir / f"{pdf_path.stem}.outcome-representation.md"
        metadata_path = profile_dir / f"{pdf_path.stem}.metadata.json"
        raw_response_path = profile_dir / f"{pdf_path.stem}.raw-response.txt"
        previous = _matching_completed_record(
            manifest,
            source_path=pdf_path,
            source_sha256=source_hash,
            output_file=profile_path,
            model=model,
            prompt_version=OUTCOME_REPRESENTATION_PROMPT_VERSION,
        )
        if previous and not force:
            record = previous.model_copy(
                update={
                    "status": BatchStatus.SKIPPED,
                    "started_at_utc": started_at,
                    "completed_at_utc": _now(),
                    "duration_seconds": round(monotonic() - timer, 3),
                }
            )
        else:
            try:
                profile, response, validation_warnings = abstract_outcome_representation_pdf(
                    pdf_path, client
                )
                write_outcome_representation_raw_response(
                    response.raw_content or response.content, raw_response_path
                )
                if profile is None:
                    write_unvalidated_outcome_representation_response(
                        response.content, validation_warnings, profile_path
                    )
                else:
                    write_outcome_representation_profile(profile, profile_path)
                    write_outcome_representation_markdown(profile, review_path)
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.OUTCOME_REPRESENTATION,
                    status=BatchStatus.COMPLETED,
                    output_file=str(profile_path),
                    metadata_file=str(metadata_path),
                    raw_response_file=str(raw_response_path),
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    profile_schema_version=OUTCOME_REPRESENTATION_SCHEMA_VERSION,
                    prompt_version=OUTCOME_REPRESENTATION_PROMPT_VERSION,
                    model=model,
                    prompt_tokens=response.prompt_tokens,
                    completion_tokens=response.completion_tokens,
                    total_tokens=response.total_tokens,
                    response_json_repaired=response.json_repaired,
                    schema_validation_warning_count=len(validation_warnings),
                    error_type="SchemaValidationWarning" if validation_warnings else None,
                    error_message="; ".join(validation_warnings) if validation_warnings else None,
                )
                _atomic_json(metadata_path, record)
            except Exception as error:  # noqa: BLE001 - batch must continue per file
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.OUTCOME_REPRESENTATION,
                    status=BatchStatus.FAILED,
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    profile_schema_version=OUTCOME_REPRESENTATION_SCHEMA_VERSION,
                    prompt_version=OUTCOME_REPRESENTATION_PROMPT_VERSION,
                    model=model,
                    error_type=type(error).__name__,
                    error_message=str(error),
                )
        manifest.records.append(record)
        _write_manifest(manifest, manifest_path, manifest_csv)
    return manifest


def run_exposure_outcome_results_batch(
    input_directory: Path,
    output_root: Path,
    *,
    force: bool = False,
    only: str | None = None,
    exclude: tuple[str, ...] = (),
    reference_workbook: Path | None = None,
) -> BatchManifest:
    """Abstract Form 10 sequentially using PDF-specific workbook references."""

    from medcurio_abstraction.llm import LiteLLMClient

    output_root = output_root.expanduser().resolve()
    workbook_path = reference_workbook or (
        Path(__file__).resolve().parents[2]
        / "instructions"
        / "Composite Reference Files Outcomes_Exposure_Design_Population.xlsx"
    )
    workbook_path = workbook_path.expanduser().resolve()
    if not workbook_path.is_file():
        raise FileNotFoundError(f"Form 10 reference workbook not found: {workbook_path}")

    client = LiteLLMClient()
    model = client.settings.model
    model_slug = _safe_slug(model)
    profile_dir = (
        output_root
        / "exposure_outcome_results"
        / model_slug
        / EXPOSURE_OUTCOME_RESULTS_PROMPT_VERSION
    )
    manifest_stem = f"exposure-outcome-results.{model_slug}"
    manifest_path = output_root / "manifests" / f"{manifest_stem}.manifest.json"
    manifest_csv = output_root / "manifests" / f"{manifest_stem}.manifest.csv"
    manifest = _load_manifest(
        manifest_path,
        stage=BatchStage.EXPOSURE_OUTCOME_RESULTS,
        input_directory=input_directory,
        output_root=output_root,
        model=model,
        prompt_version=EXPOSURE_OUTCOME_RESULTS_PROMPT_VERSION,
    )

    candidates = _pdfs(input_directory, only=only, exclude=exclude)
    matched_pdfs: list[Path] = []
    for pdf_path in candidates:
        try:
            load_reference_packet(workbook_path, pdf_path.name)
        except ValueError as error:
            if "found 0" not in str(error):
                raise
        else:
            matched_pdfs.append(pdf_path)

    for pdf_path in matched_pdfs:
        started_at = _now()
        timer = monotonic()
        source_hash = _sha256(pdf_path)
        profile_path = profile_dir / f"{pdf_path.stem}.exposure-outcome-results.json"
        review_path = profile_dir / f"{pdf_path.stem}.exposure-outcome-results.md"
        metadata_path = profile_dir / f"{pdf_path.stem}.metadata.json"
        raw_response_path = profile_dir / f"{pdf_path.stem}.raw-response.txt"
        previous = _matching_completed_record(
            manifest,
            source_path=pdf_path,
            source_sha256=source_hash,
            output_file=profile_path,
            model=model,
            prompt_version=EXPOSURE_OUTCOME_RESULTS_PROMPT_VERSION,
        )
        if previous and not force:
            record = previous.model_copy(
                update={
                    "status": BatchStatus.SKIPPED,
                    "started_at_utc": started_at,
                    "completed_at_utc": _now(),
                    "duration_seconds": round(monotonic() - timer, 3),
                }
            )
        else:
            try:
                profile, response, validation_warnings = abstract_exposure_outcome_results_pdf(
                    pdf_path, workbook_path, client
                )
                write_exposure_outcome_results_raw_response(
                    response.raw_content or response.content, raw_response_path
                )
                if profile is None:
                    write_unvalidated_exposure_outcome_results_response(
                        response.content, validation_warnings, profile_path
                    )
                else:
                    write_exposure_outcome_results_profile(profile, profile_path)
                    write_exposure_outcome_results_markdown(profile, review_path)
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.EXPOSURE_OUTCOME_RESULTS,
                    status=BatchStatus.COMPLETED,
                    output_file=str(profile_path),
                    metadata_file=str(metadata_path),
                    raw_response_file=str(raw_response_path),
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    profile_schema_version=EXPOSURE_OUTCOME_RESULTS_SCHEMA_VERSION,
                    prompt_version=EXPOSURE_OUTCOME_RESULTS_PROMPT_VERSION,
                    model=model,
                    prompt_tokens=response.prompt_tokens,
                    completion_tokens=response.completion_tokens,
                    total_tokens=response.total_tokens,
                    response_json_repaired=response.json_repaired,
                    schema_validation_warning_count=len(validation_warnings),
                    error_type="SchemaValidationWarning" if validation_warnings else None,
                    error_message="; ".join(validation_warnings) if validation_warnings else None,
                )
                _atomic_json(metadata_path, record)
            except Exception as error:  # noqa: BLE001 - batch must continue per file
                record = BatchRecord(
                    source_file=pdf_path.name,
                    source_path=str(pdf_path.resolve()),
                    source_sha256=source_hash,
                    stage=BatchStage.EXPOSURE_OUTCOME_RESULTS,
                    status=BatchStatus.FAILED,
                    started_at_utc=started_at,
                    completed_at_utc=_now(),
                    duration_seconds=round(monotonic() - timer, 3),
                    profile_schema_version=EXPOSURE_OUTCOME_RESULTS_SCHEMA_VERSION,
                    prompt_version=EXPOSURE_OUTCOME_RESULTS_PROMPT_VERSION,
                    model=model,
                    error_type=type(error).__name__,
                    error_message=str(error),
                )
        manifest.records.append(record)
        _write_manifest(manifest, manifest_path, manifest_csv)
    return manifest
