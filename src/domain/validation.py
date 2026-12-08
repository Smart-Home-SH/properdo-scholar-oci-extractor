from dataclasses import dataclass
from datetime import date, datetime, timezone
import re
from uuid import UUID

from src.domain.entities import ExtractedFieldEntity
from src.domain.enums import FieldLegibility, FieldReviewStatus

_ID_NUMBER_RE = re.compile(r"^(\d{9}|\d{12})$")
_YEAR_RE = re.compile(r"^\d{4}$")
_HS_SUBJECT_RE = re.compile(r"^grade(10|11|12)_.+$")
_VALID_GENDERS = {"nam", "nữ", "nu"}
_IDENTITY_FIELDS = {"surname_and_middle_name", "given_name", "date_of_birth", "gender"}
_MIN_YEAR = 1900


@dataclass(frozen=True)
class FieldValidationResult:
    status: FieldReviewStatus
    needs_review: bool
    review_reasons: list[str]


def _effective_value(field: ExtractedFieldEntity) -> str | None:
    raw = field.reviewer_override if field.reviewer_override is not None else field.normalized_value
    if raw is None:
        return None
    stripped = raw.strip()
    return stripped if stripped else None


def _parse_ddmmyyyy(value: str) -> date | None:
    try:
        return datetime.strptime(value, "%d/%m/%Y").date()
    except ValueError:
        return None


def _parse_year(value: str) -> int | None:
    if not _YEAR_RE.match(value):
        return None
    return int(value)


def _validate_single_field(field_name: str, value: str, current_year: int) -> list[str]:
    reasons: list[str] = []

    if field_name == "id_number":
        if not _ID_NUMBER_RE.match(value):
            reasons.append("invalid_id_number")

    elif field_name in ("date_of_birth", "issue_date"):
        parsed = _parse_ddmmyyyy(value)
        if parsed is None:
            reasons.append("invalid_date_format")
        elif parsed.year < _MIN_YEAR or parsed.year > current_year:
            reasons.append("implausible_date")

    elif field_name in ("father_birth_year", "mother_birth_year", "graduation_year"):
        year = _parse_year(value)
        if year is None or year < _MIN_YEAR or year > current_year:
            reasons.append("invalid_year")

    elif field_name == "gender":
        if value.lower() not in _VALID_GENDERS:
            reasons.append("invalid_gender")

    elif _HS_SUBJECT_RE.match(field_name):
        try:
            score = float(value.replace(",", "."))
            if not (0.0 <= score <= 10.0):
                reasons.append("invalid_subject_average")
        except ValueError:
            reasons.append("invalid_subject_average")

    elif field_name == "gpa":
        try:
            score = float(value.replace(",", "."))
            if not (0.0 <= score <= 10.0):
                reasons.append("invalid_gpa")
        except ValueError:
            reasons.append("invalid_gpa")

    elif field_name == "total_credits":
        try:
            credits = int(value)
            if not (1 <= credits <= 300):
                reasons.append("invalid_total_credits")
        except ValueError:
            reasons.append("invalid_total_credits")

    return reasons


def validate_dossier_fields(
    fields: list[ExtractedFieldEntity],
    *,
    reference_year: int | None = None,
) -> dict[UUID, FieldValidationResult]:
    """
    Validates all extracted fields in a dossier using deterministic per-field
    format/range rules, cross-document consistency checks, and AI legibility.
    Returns a mapping from ExtractedFieldEntity.id -> FieldValidationResult.
    """
    current_year = reference_year or datetime.now(timezone.utc).year

    effective_values: dict[UUID, str | None] = {f.id: _effective_value(f) for f in fields}
    reasons_by_id: dict[UUID, list[str]] = {f.id: [] for f in fields}

    # 1. Per-field deterministic validation & legibility
    for f in fields:
        val = effective_values[f.id]
        if val is None:
            reasons_by_id[f.id].append("missing_value")
            continue

        reasons_by_id[f.id].extend(_validate_single_field(f.field_name, val, current_year))

        if f.reviewer_override is None and f.legibility == FieldLegibility.UNCERTAIN:
            reasons_by_id[f.id].append("uncertain_legibility")

    # 2. Cross-document / cross-field consistency checks
    dob_date: date | None = None
    for f in fields:
        if f.field_name == "date_of_birth":
            val = effective_values[f.id]
            if val is not None:
                parsed = _parse_ddmmyyyy(val)
                if parsed is not None:
                    dob_date = parsed
                    break

    # Group fields by source_document_id for same-document checks (e.g. diploma issue_date vs graduation_year)
    fields_by_doc: dict[UUID, list[ExtractedFieldEntity]] = {}
    for f in fields:
        fields_by_doc.setdefault(f.source_document_id, []).append(f)

    if dob_date is not None:
        for f in fields:
            val = effective_values[f.id]
            if val is None:
                continue

            if f.field_name in ("father_birth_year", "mother_birth_year"):
                parent_year = _parse_year(val)
                if parent_year is not None and parent_year > dob_date.year - 12:
                    reasons_by_id[f.id].append("inconsistent_parent_birth_year")

            elif f.field_name == "graduation_year":
                grad_year = _parse_year(val)
                if grad_year is not None and grad_year < dob_date.year + 15:
                    reasons_by_id[f.id].append("inconsistent_graduation_year")

            elif f.field_name == "issue_date":
                issue_dt = _parse_ddmmyyyy(val)
                if issue_dt is not None and issue_dt < dob_date:
                    reasons_by_id[f.id].append("inconsistent_issue_date")

    for doc_fields in fields_by_doc.values():
        grad_field = next((f for f in doc_fields if f.field_name == "graduation_year"), None)
        issue_field = next((f for f in doc_fields if f.field_name == "issue_date"), None)
        if grad_field is not None and issue_field is not None:
            grad_val = effective_values[grad_field.id]
            issue_val = effective_values[issue_field.id]
            if grad_val is not None and issue_val is not None:
                grad_year = _parse_year(grad_val)
                issue_dt = _parse_ddmmyyyy(issue_val)
                if grad_year is not None and issue_dt is not None and issue_dt.year < grad_year:
                    reasons_by_id[issue_field.id].append("inconsistent_diploma_issue_date")

    # Cross-document identity consistency (e.g. Birth Certificate vs CCCD)
    identity_by_name: dict[str, list[tuple[ExtractedFieldEntity, str]]] = {}
    for f in fields:
        if f.field_name in _IDENTITY_FIELDS:
            val = effective_values[f.id]
            if val is not None:
                norm = " ".join(val.lower().split())
                if f.field_name == "gender" and norm == "nu":
                    norm = "nữ"
                identity_by_name.setdefault(f.field_name, []).append((f, norm))

    for entries in identity_by_name.values():
        distinct_docs = {f.source_document_id for f, _ in entries}
        distinct_vals = {norm for _, norm in entries}
        if len(distinct_docs) > 1 and len(distinct_vals) > 1:
            for f, _ in entries:
                reasons_by_id[f.id].append("cross_document_mismatch")

    # 3. Compute final status & needs_review per field
    results: dict[UUID, FieldValidationResult] = {}
    for f in fields:
        val = effective_values[f.id]
        # Deduplicate while preserving order
        reasons = list(dict.fromkeys(reasons_by_id[f.id]))

        if val is None:
            status = FieldReviewStatus.MISSING
            needs_review = True
        elif reasons:
            status = FieldReviewStatus.NEEDS_REVIEW
            needs_review = True
        elif f.reviewer_override is not None:
            status = FieldReviewStatus.OVERRIDDEN
            needs_review = False
        else:
            status = FieldReviewStatus.VALID
            needs_review = False

        results[f.id] = FieldValidationResult(
            status=status,
            needs_review=needs_review,
            review_reasons=reasons,
        )

    return results
