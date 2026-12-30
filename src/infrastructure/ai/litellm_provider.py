import base64
import io
import json
import logging
from typing import BinaryIO
import litellm

logger = logging.getLogger(__name__)


MAX_PDF_PAGES = 5


def prepare_image_payloads(
    content_bytes: bytes, content_type: str, max_pages: int = MAX_PDF_PAGES
) -> list[tuple[str, str]]:
    """
    Converts document bytes to clean base64 image tuples (base64_str, mime_type).
    Renders up to `max_pages` PDF pages using pypdfium2 if a PDF is provided.
    """
    if content_type == "application/pdf" or content_bytes.startswith(b"%PDF-"):
        try:
            import pypdfium2 as pdfium

            pdf = pdfium.PdfDocument(content_bytes)
            page_count = min(len(pdf), max_pages)
            if page_count > 0:
                images: list[tuple[str, str]] = []
                for idx in range(page_count):
                    pil_image = pdf[idx].render(scale=1.5).to_pil()
                    buf = io.BytesIO()
                    pil_image.save(buf, format="JPEG")
                    b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
                    images.append((b64, "image/jpeg"))
                return images
        except Exception as e:
            logger.warning(f"Could not render PDF via pypdfium2: {e}")

    mime = content_type if content_type.startswith("image/") else "image/jpeg"
    b64 = base64.b64encode(content_bytes).decode("utf-8")
    return [(b64, mime)]


def _image_url_blocks(images: list[tuple[str, str]]) -> list[dict]:
    return [
        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}
        for b64, mime in images
    ]
from src.application.interfaces.ai import (
    ExtractedFieldData,
    ExtractionResult,
    IAiExtractionProvider,
)
from src.config import settings
from src.domain.enums import DocumentType, FieldLegibility


def _normalize_raw_value(raw_value: object) -> str | None:
    if raw_value is None:
        return None
    if isinstance(raw_value, str):
        stripped = raw_value.strip()
        if not stripped or stripped.lower() in {"null", "none", "n/a"}:
            return None
        return stripped
    return str(raw_value).strip() or None


def _parse_legibility(raw_value: object, raw_legibility: object) -> FieldLegibility:
    if _normalize_raw_value(raw_value) is None:
        return FieldLegibility.NOT_FOUND

    if isinstance(raw_legibility, str):
        normalized = raw_legibility.strip().lower()
        for level in FieldLegibility:
            if level.value == normalized:
                return level

    return FieldLegibility.UNCERTAIN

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
        "surname_and_middle_name",
        "given_name",
        "date_of_birth",
        "gender",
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
    DocumentType.COLLEGE_TRANSCRIPT: [
        "total_credits",
        "gpa",
    ],
    DocumentType.UNIVERSITY_TRANSCRIPT: [
        "total_credits",
        "gpa",
    ],
}

FIELD_DESCRIPTIONS = {
    "surname_and_middle_name": "Họ và tên đệm (family name + middle name ONLY, EXCLUDING the final given_name word — e.g. for 'NGUYỄN VĂN AN', surname_and_middle_name='NGUYỄN VĂN' and given_name='AN')",
    "given_name": "Tên (final given name word only, not the full name — e.g. for 'NGUYỄN VĂN AN', given_name='AN')",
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
    "issue_date": "Ngày cấp (date of issue ONLY — format: dd/mm/yyyy; NEVER use expiration date 'Có giá trị đến / Date of expiry'; set null if not visible on the document)",
    "issuing_authority": "Nơi cấp — official police issuing authority printed on the ID card itself (e.g. Cục CSQL HC về TTXH / Công an tỉnh); ignore any notarization or certification stamp (công chứng/chứng thực); set null if not visible on the document — never invent or guess",
    "institution_name": "Tên trường cấp bằng",
    "diploma_number": "Số văn bằng",
    "registry_number": "Số vào sổ cấp bằng",
    "graduation_year": "Năm tốt nghiệp — 4-digit year only",
    "major": "Ngành học đã tốt nghiệp",
    "exam_session": "Khóa thi",
    "exam_council": "Hội đồng thi",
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

    async def _call_vision_json(
        self, prompt: str, images: list[tuple[str, str]], label: str
    ) -> dict:
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    *_image_url_blocks(images),
                ],
            }
        ]
        kwargs: dict = {
            "model": self.model_name,
            "messages": messages,
            "response_format": {"type": "json_object"},
        }
        is_ollama = self.model_name.startswith("ollama")
        is_thinking = "thinking" in self.model_name.lower()
        if is_ollama:
            if is_thinking:
                # Qwen3 thinking models enter greedy repetition loops at temperature=0.
                kwargs["temperature"] = 0.2
                kwargs["top_p"] = 0.8
                kwargs["frequency_penalty"] = 1.05
                kwargs["num_ctx"] = 12288
                kwargs["max_tokens"] = 4096
            else:
                kwargs["temperature"] = 0
                kwargs["num_ctx"] = 8192
                kwargs["max_tokens"] = 2048
            kwargs["seed"] = 42
        else:
            kwargs["temperature"] = 0
        if self.api_key:
            kwargs["api_key"] = self.api_key
        if self.api_base:
            kwargs["api_base"] = self.api_base

        last_err: Exception | None = None
        max_attempts = 2 if self.model_name.startswith("ollama") else 1
        for attempt in range(max_attempts):
            if attempt > 0:
                kwargs["seed"] = 42 + attempt
                logger.warning(f"Retrying LiteLLM {label} (attempt {attempt + 1}/{max_attempts}) after: {last_err}")

            response = await litellm.acompletion(**kwargs)
            choice = response.choices[0]
            finish_reason = getattr(choice, "finish_reason", None)
            if finish_reason == "length":
                last_err = ValueError(f"LiteLLM {label} response truncated (finish_reason=length)")
                continue

            text_content = (choice.message.content or "").strip()
            if not text_content:
                last_err = ValueError(f"LiteLLM {label} returned empty content")
                continue

            logger.info(f"LiteLLM {label} response ({self.model_name}): {text_content}")
            parsed = json.loads(text_content)
            if not isinstance(parsed, dict) or not parsed:
                last_err = ValueError(f"LiteLLM {label} returned empty or non-object JSON")
                continue
            return parsed

        raise last_err or ValueError(f"LiteLLM {label} failed after {max_attempts} attempts")

    async def classify_async(
        self, file_content: bytes | BinaryIO, content_type: str
    ) -> DocumentType:
        content_bytes = (
            file_content
            if isinstance(file_content, bytes)
            else file_content.read()
        )
        images = prepare_image_payloads(content_bytes, content_type, max_pages=2)

        prompt = """
        You are classifying Vietnamese university admission documents.
        Classify this document as exactly one of:
        - HighSchoolDiploma    (bằng tốt nghiệp THPT)
        - CollegeDiploma       (bằng tốt nghiệp cao đẳng)
        - UniversityDiploma    (bằng tốt nghiệp đại học)
        - HighSchoolTranscript (học bạ THPT / bảng điểm lớp 10, 11, 12)
        - CollegeTranscript    (bảng điểm cao đẳng)
        - UniversityTranscript (bảng điểm đại học)
        - BirthCertificate     (giấy khai sinh)
        - NationalId           (căn cước công dân / chứng minh nhân dân)
        - Unknown              (does not match any type above)

        Respond ONLY with JSON: {"type": "TypeName"}
        """

        try:
            parsed = await self._call_vision_json(prompt, images, "classify")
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
        if (
            document_type != DocumentType.HIGH_SCHOOL_TRANSCRIPT
            and document_type not in FIELDS_BY_TYPE
        ):
            return ExtractionResult(
                success=False, fields=[], error_message="Unsupported document type"
            )

        content_bytes = (
            file_content
            if isinstance(file_content, bytes)
            else file_content.read()
        )
        images = prepare_image_payloads(content_bytes, content_type)

        if document_type == DocumentType.HIGH_SCHOOL_TRANSCRIPT:
            return await self._extract_high_school_transcript_async(images)

        field_names = FIELDS_BY_TYPE[document_type]
        field_lines = "\n".join(
            [
                f"- {f}: {FIELD_DESCRIPTIONS.get(f, f)}"
                for f in field_names
            ]
        )

        prompt = (
            f"Extract these fields from the Vietnamese {document_type.name} document:\n"
            f"{field_lines}\n\n"
            "Rules:\n"
            "- Preserve exact Vietnamese diacritics (dấu tiếng Việt).\n"
            "- Use JSON null (never the string \"null\") when a field is not present.\n"
            "For each field return its value and visual legibility as one of:\n"
            '- "clear": text is sharp and unambiguous\n'
            '- "uncertain": text is blurry, partially obscured, handwritten, or hard to read\n'
            '- "not_found": field is not present on the document (set value to null)\n\n'
            "Respond ONLY with JSON like:\n"
            '{"field_name": {"value": "extracted text or null", "legibility": "clear"}, ...}'
        )

        try:
            parsed = await self._call_vision_json(
                prompt, images, f"extract ({document_type.name})"
            )

            if (
                not any(name in parsed for name in field_names)
                and len(parsed) == 1
                and isinstance(next(iter(parsed.values())), dict)
            ):
                parsed = next(iter(parsed.values()))

            extracted_fields: list[ExtractedFieldData] = []
            matched_count = 0
            for name in field_names:
                if name in parsed and isinstance(parsed[name], dict):
                    matched_count += 1
                    raw_val = parsed[name].get("value")
                    val = _normalize_raw_value(raw_val)
                    legibility = _parse_legibility(raw_val, parsed[name].get("legibility"))
                    extracted_fields.append(
                        ExtractedFieldData(
                            field_name=name, value=val, legibility=legibility
                        )
                    )
                elif name in parsed:
                    matched_count += 1
                    raw_val = parsed[name]
                    val = _normalize_raw_value(raw_val)
                    legibility = FieldLegibility.CLEAR if val is not None else FieldLegibility.NOT_FOUND
                    extracted_fields.append(
                        ExtractedFieldData(
                            field_name=name, value=val, legibility=legibility
                        )
                    )
                else:
                    extracted_fields.append(
                        ExtractedFieldData(
                            field_name=name,
                            value=None,
                            legibility=FieldLegibility.NOT_FOUND,
                        )
                    )

            if matched_count == 0:
                return ExtractionResult(
                    success=False,
                    fields=[],
                    error_message="LLM response contained none of the expected fields",
                )

            return ExtractionResult(success=True, fields=extracted_fields)
        except Exception as ex:
            logger.error(f"Field extraction failed: {ex}", exc_info=True)
            return ExtractionResult(
                success=False, fields=[], error_message=f"Extraction failed: {str(ex)}"
            )

    async def _extract_high_school_transcript_async(
        self, images: list[tuple[str, str]]
    ) -> ExtractionResult:
        prompt = (
            "Extract the full-year average score (Điểm trung bình cả năm, scale 0–10) "
            "for EVERY subject in grades 10, 11, and 12 present on this Vietnamese "
            "High School Transcript (Học bạ THPT / Bảng điểm lớp 10, 11, 12).\n"
            "Use the exact subject names as printed on the transcript.\n"
            "For each subject entry return its grade (10, 11, or 12), subject name, "
            "value (or null if missing), and visual legibility as one of:\n"
            '- "clear": text is sharp and unambiguous\n'
            '- "uncertain": text is blurry, partially obscured, handwritten, or hard to read\n'
            '- "not_found": score is missing (set value to null)\n\n'
            "Respond ONLY with JSON like:\n"
            '{"subjects": [{"grade": 10, "subject": "Toán", "value": "8.5", "legibility": "clear"}, ...]}'
        )

        try:
            parsed = await self._call_vision_json(
                prompt, images, "extract (HIGH_SCHOOL_TRANSCRIPT)"
            )
            raw_subjects = parsed.get("subjects", [])
            if not isinstance(raw_subjects, list):
                raw_subjects = []

            extracted_fields: list[ExtractedFieldData] = []
            for item in raw_subjects:
                if not isinstance(item, dict):
                    continue
                try:
                    grade = int(item.get("grade"))
                except (TypeError, ValueError):
                    continue
                if grade not in (10, 11, 12):
                    continue
                subject = str(item.get("subject", "")).strip()
                if not subject:
                    continue

                raw_val = item.get("value")
                val = _normalize_raw_value(raw_val)
                legibility = _parse_legibility(raw_val, item.get("legibility"))
                extracted_fields.append(
                    ExtractedFieldData(
                        field_name=f"grade{grade}_{subject}",
                        value=val,
                        legibility=legibility,
                    )
                )

            if not extracted_fields:
                return ExtractionResult(
                    success=False,
                    fields=[],
                    error_message="No transcript subjects extracted",
                )

            return ExtractionResult(success=True, fields=extracted_fields)
        except Exception as ex:
            logger.error(f"High school transcript extraction failed: {ex}", exc_info=True)
            return ExtractionResult(
                success=False, fields=[], error_message=f"Extraction failed: {str(ex)}"
            )
