from uuid import uuid4

from src.domain.entities import ExtractedFieldEntity
from src.domain.enums import FieldLegibility, FieldReviewStatus
from src.domain.validation import validate_dossier_fields


def _field(
    field_name: str,
    value: str | None,
    *,
    legibility: FieldLegibility = FieldLegibility.CLEAR,
    reviewer_override: str | None = None,
    dossier_id=None,
    doc_id=None,
) -> ExtractedFieldEntity:
    return ExtractedFieldEntity(
        dossier_id=dossier_id or uuid4(),
        source_document_id=doc_id or uuid4(),
        field_name=field_name,
        normalized_value=value,
        legibility=legibility,
        reviewer_override=reviewer_override,
    )


def test_valid_fields_have_valid_status_and_no_review():
    dossier_id = uuid4()
    birth_doc = uuid4()
    id_doc = uuid4()
    diploma_doc = uuid4()
    transcript_doc = uuid4()

    fields = [
        _field("date_of_birth", "10/05/2004", dossier_id=dossier_id, doc_id=birth_doc),
        _field("gender", "Nam", dossier_id=dossier_id, doc_id=birth_doc),
        _field("father_birth_year", "1975", dossier_id=dossier_id, doc_id=birth_doc),
        _field("mother_birth_year", "1978", dossier_id=dossier_id, doc_id=birth_doc),
        _field("id_number", "001204012345", dossier_id=dossier_id, doc_id=id_doc),
        _field("issue_date", "15/03/2021", dossier_id=dossier_id, doc_id=id_doc),
        _field("graduation_year", "2022", dossier_id=dossier_id, doc_id=diploma_doc),
        _field("issue_date", "20/07/2022", dossier_id=dossier_id, doc_id=diploma_doc),
        _field("grade10_Toán", "8.0", dossier_id=dossier_id, doc_id=transcript_doc),
        _field("grade11_Ngữ văn", "7.5", dossier_id=dossier_id, doc_id=transcript_doc),
        _field("grade12_Tiếng Anh", "8.5", dossier_id=dossier_id, doc_id=transcript_doc),
        _field("gpa", "3.4", dossier_id=dossier_id, doc_id=transcript_doc),
        _field("total_credits", "120", dossier_id=dossier_id, doc_id=transcript_doc),
    ]

    results = validate_dossier_fields(fields, reference_year=2026)
    for f in fields:
        res = results[f.id]
        assert res.status == FieldReviewStatus.VALID, f"{f.field_name}: {res}"
        assert res.needs_review is False
        assert res.review_reasons == []


def test_invalid_per_field_formats_flagged():
    fields = [
        _field("id_number", "12345"),
        _field("date_of_birth", "2004-05-10"),
        _field("issue_date", "31/02/2021"),
        _field("graduation_year", "22"),
        _field("gender", "Unknown"),
        _field("grade12_Toán", "12.5"),
        _field("gpa", "abc"),
        _field("total_credits", "0"),
    ]

    results = validate_dossier_fields(fields, reference_year=2026)

    assert results[fields[0].id].review_reasons == ["invalid_id_number"]
    assert results[fields[1].id].review_reasons == ["invalid_date_format"]
    assert results[fields[2].id].review_reasons == ["invalid_date_format"]
    assert results[fields[3].id].review_reasons == ["invalid_year"]
    assert results[fields[4].id].review_reasons == ["invalid_gender"]
    assert results[fields[5].id].review_reasons == ["invalid_subject_average"]
    assert results[fields[6].id].review_reasons == ["invalid_gpa"]
    assert results[fields[7].id].review_reasons == ["invalid_total_credits"]

    for f in fields:
        assert results[f.id].status == FieldReviewStatus.NEEDS_REVIEW
        assert results[f.id].needs_review is True


def test_missing_value_and_uncertain_legibility():
    missing_f = _field("id_number", None, legibility=FieldLegibility.NOT_FOUND)
    blank_f = _field("given_name", "   ", legibility=FieldLegibility.CLEAR)
    uncertain_f = _field("given_name", "MINH", legibility=FieldLegibility.UNCERTAIN)

    results = validate_dossier_fields([missing_f, blank_f, uncertain_f], reference_year=2026)

    assert results[missing_f.id].status == FieldReviewStatus.MISSING
    assert results[missing_f.id].needs_review is True
    assert results[missing_f.id].review_reasons == ["missing_value"]

    assert results[blank_f.id].status == FieldReviewStatus.MISSING
    assert results[blank_f.id].needs_review is True

    assert results[uncertain_f.id].status == FieldReviewStatus.NEEDS_REVIEW
    assert results[uncertain_f.id].needs_review is True
    assert results[uncertain_f.id].review_reasons == ["uncertain_legibility"]


def test_reviewer_override_clears_uncertain_legibility_when_valid():
    f_valid_override = _field(
        "id_number",
        "1234",
        legibility=FieldLegibility.UNCERTAIN,
        reviewer_override="001204012345",
    )
    f_invalid_override = _field(
        "id_number",
        "1234",
        legibility=FieldLegibility.UNCERTAIN,
        reviewer_override="bad",
    )

    results = validate_dossier_fields([f_valid_override, f_invalid_override], reference_year=2026)

    assert results[f_valid_override.id].status == FieldReviewStatus.OVERRIDDEN
    assert results[f_valid_override.id].needs_review is False
    assert results[f_valid_override.id].review_reasons == []

    assert results[f_invalid_override.id].status == FieldReviewStatus.NEEDS_REVIEW
    assert results[f_invalid_override.id].needs_review is True
    assert results[f_invalid_override.id].review_reasons == ["invalid_id_number"]


def test_cross_document_consistency_checks():
    dossier_id = uuid4()
    birth_doc = uuid4()
    id_doc = uuid4()
    diploma_doc = uuid4()

    dob = _field("date_of_birth", "10/05/2004", dossier_id=dossier_id, doc_id=birth_doc)
    bad_father = _field("father_birth_year", "2000", dossier_id=dossier_id, doc_id=birth_doc)
    bad_id_issue = _field("issue_date", "01/01/2000", dossier_id=dossier_id, doc_id=id_doc)
    bad_grad = _field("graduation_year", "2010", dossier_id=dossier_id, doc_id=diploma_doc)
    bad_diploma_issue = _field("issue_date", "15/06/2009", dossier_id=dossier_id, doc_id=diploma_doc)

    results = validate_dossier_fields(
        [dob, bad_father, bad_id_issue, bad_grad, bad_diploma_issue],
        reference_year=2026,
    )

    assert "inconsistent_parent_birth_year" in results[bad_father.id].review_reasons
    assert "inconsistent_issue_date" in results[bad_id_issue.id].review_reasons
    assert "inconsistent_graduation_year" in results[bad_grad.id].review_reasons
    assert "inconsistent_diploma_issue_date" in results[bad_diploma_issue.id].review_reasons


def test_cross_document_identity_mismatch():
    dossier_id = uuid4()
    birth_doc = uuid4()
    id_doc = uuid4()

    birth_name = _field("given_name", "AN", dossier_id=dossier_id, doc_id=birth_doc)
    cccd_name = _field("given_name", "BÌNH", dossier_id=dossier_id, doc_id=id_doc)
    birth_gender = _field("gender", "Nữ", dossier_id=dossier_id, doc_id=birth_doc)
    cccd_gender = _field("gender", "nu", dossier_id=dossier_id, doc_id=id_doc)

    results = validate_dossier_fields(
        [birth_name, cccd_name, birth_gender, cccd_gender],
        reference_year=2026,
    )

    assert "cross_document_mismatch" in results[birth_name.id].review_reasons
    assert "cross_document_mismatch" in results[cccd_name.id].review_reasons
    assert results[birth_gender.id].status == FieldReviewStatus.VALID
    assert results[cccd_gender.id].status == FieldReviewStatus.VALID
