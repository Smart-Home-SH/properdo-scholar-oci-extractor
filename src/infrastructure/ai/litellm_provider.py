import base64
import io
import json
import logging
from typing import BinaryIO
import litellm

logger = logging.getLogger(__name__)


def prepare_image_payload(content_bytes: bytes, content_type: str) -> tuple[str, str]:
    """
    Ensures document bytes are converted to a clean base64 image (JPEG/PNG)
    and returns (base64_str, mime_type) where mime_type is always image/*.
    Renders PDF page 1 using pypdfium2 if a PDF is provided.
    """
    if content_type == "application/pdf" or content_bytes.startswith(b"%PDF-"):
        try:
            import pypdfium2 as pdfium
            pdf = pdfium.PdfDocument(content_bytes)
            if len(pdf) > 0:
                pil_image = pdf[0].render(scale=1.5).to_pil()
                buf = io.BytesIO()
                pil_image.save(buf, format="JPEG")
                b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
                return b64, "image/jpeg"
        except Exception as e:
            logger.warning(f"Could not render PDF via pypdfium2: {e}")

    mime = content_type if content_type.startswith("image/") else "image/jpeg"
    b64 = base64.b64encode(content_bytes).decode("utf-8")
    return b64, mime
from src.application.interfaces.ai import (
    ExtractedFieldData,
    ExtractionResult,
    IAiExtractionProvider,
)
from src.config import settings
from src.domain.enums import DocumentType

FIELDS_BY_TYPE: dict[DocumentType, list[str]] = {
    DocumentType.BIRTH_CERTIFICATE: [
        "surname_and_middle_name",
        "given_name",
        "date_of_birth",
        "place_of_birth",
        "gender",
        "ethnicity",
        "religion",
        "father_name",
        "father_birth_year",
        "mother_name",
        "mother_birth_year",
    ],
    DocumentType.NATIONAL_ID: [
        "id_number",
        "issue_date",
        "issuing_authority",
    ],
    DocumentType.HIGH_SCHOOL_DIPLOMA: [
        "institution_name",
        "diploma_number",
        "registry_number",
        "issue_date",
        "graduation_year",
        "exam_session",
        "exam_council",
    ],
    DocumentType.COLLEGE_DIPLOMA: [
        "institution_name",
        "diploma_number",
        "registry_number",
        "issue_date",
        "graduation_year",
        "major",
    ],
    DocumentType.UNIVERSITY_DIPLOMA: [
        "institution_name",
        "diploma_number",
        "registry_number",
        "issue_date",
        "graduation_year",
        "major",
    ],
    DocumentType.HIGH_SCHOOL_TRANSCRIPT: [
        "grade12_average",
    ],
    DocumentType.COLLEGE_TRANSCRIPT: [
        "institution_name",
        "total_credits",
        "gpa",
    ],
    DocumentType.UNIVERSITY_TRANSCRIPT: [
        "institution_name",
        "total_credits",
        "gpa",
    ],
}

FIELD_DESCRIPTIONS = {
    "surname_and_middle_name": "Họ và tên đệm (family name + middle name)",
    "given_name": "Tên (given name only, not the full name)",
    "date_of_birth": "Ngày sinh — format: dd/mm/yyyy",
    "place_of_birth": "Nơi sinh",
    "gender": "Giới tính (e.g. Nam / Nữ)",
    "ethnicity": "Dân tộc",
    "religion": "Tôn giáo",
    "father_name": "Họ tên cha (full name of father)",
    "father_birth_year": "Năm sinh cha — 4-digit year only",
    "mother_name": "Họ tên mẹ (full name of mother)",
    "mother_birth_year": "Năm sinh mẹ — 4-digit year only",
    "id_number": "Số CCCD (12-digit national ID number)",
    "issue_date": "Ngày cấp — format: dd/mm/yyyy",
    "issuing_authority": "Nơi cấp (authority/place that issued the document)",
    "institution_name": "Tên trường cấp bằng",
    "diploma_number": "Số văn bằng",
    "registry_number": "Số vào sổ cấp bằng",
    "graduation_year": "Năm tốt nghiệp — 4-digit year only",
    "major": "Ngành học đã tốt nghiệp",
    "exam_session": "Khóa thi",
    "exam_council": "Hội đồng thi",
    "grade12_average": "Điểm trung bình cả năm lớp 12 — scale 0–10",
    "total_credits": "Tổng số tín chỉ toàn khóa",
    "gpa": "Điểm trung bình tốt nghiệp — prefer 4-point scale if both scales present",
}


class LiteLLMAiExtractionProvider(IAiExtractionProvider):
    def __init__(
        self,
        model_name: str | None = None,
        api_key: str | None = None,
        api_base: str | None = None,
    ):
        self.model_name = model_name or settings.ai_model_name
        self.api_key = api_key or settings.ai_api_key
        default_base = "http://localhost:11434" if self.model_name.startswith("ollama") else None
        self.api_base = api_base or settings.ai_api_base or default_base

    async def classify_async(
        self, file_content: bytes | BinaryIO, content_type: str
    ) -> DocumentType:
        content_bytes = (
            file_content
            if isinstance(file_content, bytes)
            else file_content.read()
        )
        base64_data, mime = prepare_image_payload(content_bytes, content_type)

        prompt = """
        You are classifying Vietnamese university admission documents.
        Classify this document as exactly one of:
        - HighSchoolDiploma    (bằng tốt nghiệp THPT)
        - CollegeDiploma       (bằng tốt nghiệp cao đẳng)
        - UniversityDiploma    (bằng tốt nghiệp đại học)
        - HighSchoolTranscript (học bạ THPT / bảng điểm lớp 12)
        - CollegeTranscript    (bảng điểm cao đẳng)
        - UniversityTranscript (bảng điểm đại học)
        - BirthCertificate     (giấy khai sinh)
        - NationalId           (căn cước công dân / chứng minh nhân dân)
        - Unknown              (does not match any type above)

        Respond ONLY with JSON: {"type": "TypeName"}
        """

        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{mime};base64,{base64_data}"
                        },
                    },
                ],
            }
        ]

        kwargs: dict = {
            "model": self.model_name,
            "messages": messages,
            "response_format": {"type": "json_object"},
        }
        if self.api_key:
            kwargs["api_key"] = self.api_key
        if self.api_base:
            kwargs["api_base"] = self.api_base

        try:
            response = await litellm.acompletion(**kwargs)

            text_content = response.choices[0].message.content or "{}"
            logger.info(f"LiteLLM classify response ({self.model_name}): {text_content}")
            parsed = json.loads(text_content)
            type_str = str(parsed.get("type", "")).strip()

            normalized_type = type_str.replace("_", "").lower()
            for doc_type in DocumentType:
                if doc_type.name.replace("_", "").lower() == normalized_type:
                    return doc_type

            return DocumentType.UNKNOWN
        except Exception as ex:
            logger.error(f"Document classification failed: {ex}", exc_info=True)
            return DocumentType.UNKNOWN

    async def extract_async(
        self,
        file_content: bytes | BinaryIO,
        document_type: DocumentType,
        content_type: str = "image/jpeg",
    ) -> ExtractionResult:
        if document_type not in FIELDS_BY_TYPE:
            return ExtractionResult(
                success=False, fields=[], error_message="Unsupported document type"
            )

        field_names = FIELDS_BY_TYPE[document_type]
        content_bytes = (
            file_content
            if isinstance(file_content, bytes)
            else file_content.read()
        )
        base64_data, mime = prepare_image_payload(content_bytes, content_type)

        field_lines = "\n".join(
            [
                f"- {f}: {FIELD_DESCRIPTIONS.get(f, f)}"
                for f in field_names
            ]
        )

        prompt = (
            f"Extract these fields from the Vietnamese {document_type.name} document:\n"
            f"{field_lines}\n\n"
            "For each field return its value and your confidence (0.0 to 1.0).\n"
            "If a field cannot be found, set value to null and confidence to 0.0.\n\n"
            "Respond ONLY with JSON like:\n"
            '{"field_name": {"value": "extracted text or null", "confidence": 0.95}, ...}'
        )

        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{mime};base64,{base64_data}"
                        },
                    },
                ],
            }
        ]

        kwargs: dict = {
            "model": self.model_name,
            "messages": messages,
            "response_format": {"type": "json_object"},
        }
        if self.api_key:
            kwargs["api_key"] = self.api_key
        if self.api_base:
            kwargs["api_base"] = self.api_base

        try:
            response = await litellm.acompletion(**kwargs)

            text_content = response.choices[0].message.content or "{}"
            logger.info(f"LiteLLM extract response ({self.model_name}, {document_type.name}): {text_content}")
            parsed = json.loads(text_content)

            extracted_fields: list[ExtractedFieldData] = []
            for name in field_names:
                if name in parsed and isinstance(parsed[name], dict):
                    raw_val = parsed[name].get("value")
                    val = str(raw_val) if raw_val is not None else None
                    conf = float(parsed[name].get("confidence", 0.5))
                    extracted_fields.append(
                        ExtractedFieldData(
                            field_name=name, value=val, confidence_score=conf
                        )
                    )
                else:
                    extracted_fields.append(
                        ExtractedFieldData(
                            field_name=name, value=None, confidence_score=0.0
                        )
                    )

            return ExtractionResult(success=True, fields=extracted_fields)
        except Exception as ex:
            logger.error(f"Field extraction failed: {ex}", exc_info=True)
            return ExtractionResult(
                success=False, fields=[], error_message=f"Extraction failed: {str(ex)}"
            )
