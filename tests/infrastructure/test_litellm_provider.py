import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from src.domain.enums import DocumentType, FieldLegibility
from src.infrastructure.ai.litellm_provider import LiteLLMAiExtractionProvider, _parse_legibility


def test_parse_legibility_rules():
    assert _parse_legibility("001204012345", "clear") == FieldLegibility.CLEAR
    assert _parse_legibility("001204012345", "UNCERTAIN") == FieldLegibility.UNCERTAIN
    assert _parse_legibility(None, "clear") == FieldLegibility.NOT_FOUND
    assert _parse_legibility("   ", "clear") == FieldLegibility.NOT_FOUND
    assert _parse_legibility("001204012345", "unknown_label") == FieldLegibility.UNCERTAIN
    assert _parse_legibility("001204012345", None) == FieldLegibility.UNCERTAIN


@pytest.mark.asyncio
async def test_litellm_extract_parses_legibility():
    payload = {
        "surname_and_middle_name": {"value": "NGUYEN VAN", "legibility": "clear"},
        "given_name": {"value": "A", "legibility": "clear"},
        "date_of_birth": {"value": "10/05/2004", "legibility": "clear"},
        "gender": {"value": "Nam", "legibility": "clear"},
        "id_number": {"value": "001204012345", "legibility": "clear"},
        "issue_date": {"value": "15/03/2021", "legibility": "uncertain"},
        "issuing_authority": {"value": None, "legibility": "not_found"},
    }
    mock_response = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))]
    )

    provider = LiteLLMAiExtractionProvider(model_name="gemini/gemini-2.5-flash", api_key="test")
    with patch("litellm.acompletion", new=AsyncMock(return_value=mock_response)):
        result = await provider.extract_async(b"fake-img", DocumentType.NATIONAL_ID, "image/jpeg")

    assert result.success is True
    by_name = {f.field_name: f for f in result.fields}
    assert set(by_name.keys()) == {
        "surname_and_middle_name",
        "given_name",
        "date_of_birth",
        "gender",
        "id_number",
        "issue_date",
        "issuing_authority",
    }
    assert by_name["id_number"].value == "001204012345"
    assert by_name["id_number"].legibility == FieldLegibility.CLEAR
    assert by_name["issue_date"].legibility == FieldLegibility.UNCERTAIN
    assert by_name["issuing_authority"].value is None
    assert by_name["issuing_authority"].legibility == FieldLegibility.NOT_FOUND


@pytest.mark.asyncio
async def test_litellm_extract_high_school_transcript_subjects():
    payload = {
        "subjects": [
            {"grade": 10, "subject": "Toán", "value": "8.5", "legibility": "clear"},
            {"grade": 11, "subject": "Ngữ văn", "value": "7.8", "legibility": "uncertain"},
            {"grade": 12, "subject": "Tiếng Anh", "value": None, "legibility": "not_found"},
            {"grade": 9, "subject": "Ignored", "value": "9.0", "legibility": "clear"},
        ]
    }
    mock_response = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))]
    )

    provider = LiteLLMAiExtractionProvider(model_name="gemini/gemini-2.5-flash", api_key="test")
    with patch("litellm.acompletion", new=AsyncMock(return_value=mock_response)):
        result = await provider.extract_async(
            b"fake-img", DocumentType.HIGH_SCHOOL_TRANSCRIPT, "image/jpeg"
        )

    assert result.success is True
    by_name = {f.field_name: f for f in result.fields}
    assert set(by_name.keys()) == {"grade10_Toán", "grade11_Ngữ văn", "grade12_Tiếng Anh"}
    assert by_name["grade10_Toán"].value == "8.5"
    assert by_name["grade10_Toán"].legibility == FieldLegibility.CLEAR
    assert by_name["grade11_Ngữ văn"].legibility == FieldLegibility.UNCERTAIN
    assert by_name["grade12_Tiếng Anh"].value is None
    assert by_name["grade12_Tiếng Anh"].legibility == FieldLegibility.NOT_FOUND


def test_transcript_fields_match_csv():
    from src.infrastructure.ai.litellm_provider import FIELDS_BY_TYPE

    assert FIELDS_BY_TYPE[DocumentType.COLLEGE_TRANSCRIPT] == ["total_credits", "gpa"]
    assert FIELDS_BY_TYPE[DocumentType.UNIVERSITY_TRANSCRIPT] == ["total_credits", "gpa"]
