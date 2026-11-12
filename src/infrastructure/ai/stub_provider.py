from typing import BinaryIO
from src.application.interfaces.ai import ExtractedFieldData, ExtractionResult, IAiExtractionProvider
from src.domain.enums import DocumentType

FIELDS_BY_TYPE: dict[DocumentType, list[ExtractedFieldData]] = {
    DocumentType.BIRTH_CERTIFICATE: [
        ExtractedFieldData(field_name="surname_and_middle_name", value="NGUYEN VAN", confidence_score=0.96, source_page="page:1"),
        ExtractedFieldData(field_name="given_name", value="A", confidence_score=0.96, source_page="page:1"),
        ExtractedFieldData(field_name="date_of_birth", value="10/05/1999", confidence_score=0.94, source_page="page:1"),
        ExtractedFieldData(field_name="place_of_birth", value="HA NOI", confidence_score=0.87, source_page="page:1"),
        ExtractedFieldData(field_name="gender", value="Nam", confidence_score=0.95, source_page="page:1"),
        ExtractedFieldData(field_name="ethnicity", value="Kinh", confidence_score=0.90, source_page="page:1"),
        ExtractedFieldData(field_name="religion", value="Không", confidence_score=0.88, source_page="page:1"),
        ExtractedFieldData(field_name="father_name", value="NGUYEN VAN B", confidence_score=0.92, source_page="page:1"),
        ExtractedFieldData(field_name="father_birth_year", value="1970", confidence_score=0.91, source_page="page:1"),
        ExtractedFieldData(field_name="mother_name", value="TRAN THI C", confidence_score=0.92, source_page="page:1"),
        ExtractedFieldData(field_name="mother_birth_year", value="1973", confidence_score=0.91, source_page="page:1"),
    ],
    DocumentType.NATIONAL_ID: [
        ExtractedFieldData(field_name="id_number", value="001099000000", confidence_score=0.99, source_page="page:1"),
        ExtractedFieldData(field_name="issue_date", value="15/03/2021", confidence_score=0.95, source_page="page:1"),
        ExtractedFieldData(field_name="issuing_authority", value="CUC CSQL HKTT VA DLQG VE DAN CU", confidence_score=0.85, source_page="page:1"),
    ],
    DocumentType.HIGH_SCHOOL_DIPLOMA: [
        ExtractedFieldData(field_name="institution_name", value="TRUONG THPT ABC", confidence_score=0.90, source_page="page:1"),
        ExtractedFieldData(field_name="diploma_number", value="S001234", confidence_score=0.88, source_page="page:1"),
        ExtractedFieldData(field_name="registry_number", value="123/2022", confidence_score=0.85, source_page="page:1"),
        ExtractedFieldData(field_name="issue_date", value="20/07/2022", confidence_score=0.92, source_page="page:1"),
        ExtractedFieldData(field_name="graduation_year", value="2022", confidence_score=0.95, source_page="page:1"),
        ExtractedFieldData(field_name="exam_session", value="2022", confidence_score=0.93, source_page="page:1"),
        ExtractedFieldData(field_name="exam_council", value="HOI DONG THI TINH HA NOI", confidence_score=0.80, source_page="page:1"),
    ],
    DocumentType.COLLEGE_DIPLOMA: [
        ExtractedFieldData(field_name="institution_name", value="TRUONG CAO DANG XYZ", confidence_score=0.90, source_page="page:1"),
        ExtractedFieldData(field_name="diploma_number", value="S005678", confidence_score=0.88, source_page="page:1"),
        ExtractedFieldData(field_name="registry_number", value="456/2024", confidence_score=0.85, source_page="page:1"),
        ExtractedFieldData(field_name="issue_date", value="15/08/2024", confidence_score=0.92, source_page="page:1"),
        ExtractedFieldData(field_name="graduation_year", value="2024", confidence_score=0.95, source_page="page:1"),
        ExtractedFieldData(field_name="major", value="CONG NGHE THONG TIN", confidence_score=0.89, source_page="page:1"),
    ],
    DocumentType.UNIVERSITY_DIPLOMA: [
        ExtractedFieldData(field_name="institution_name", value="TRUONG DAI HOC XYZ", confidence_score=0.90, source_page="page:1"),
        ExtractedFieldData(field_name="diploma_number", value="S009999", confidence_score=0.88, source_page="page:1"),
        ExtractedFieldData(field_name="registry_number", value="789/2024", confidence_score=0.85, source_page="page:1"),
        ExtractedFieldData(field_name="issue_date", value="20/11/2024", confidence_score=0.92, source_page="page:1"),
        ExtractedFieldData(field_name="graduation_year", value="2024", confidence_score=0.95, source_page="page:1"),
        ExtractedFieldData(field_name="major", value="QUAN TRI KINH DOANH", confidence_score=0.89, source_page="page:1"),
    ],
    DocumentType.HIGH_SCHOOL_TRANSCRIPT: [
        ExtractedFieldData(field_name="grade12_average", value="8.2", confidence_score=0.91, source_page="page:3"),
    ],
    DocumentType.COLLEGE_TRANSCRIPT: [
        ExtractedFieldData(field_name="institution_name", value="TRUONG CAO DANG XYZ", confidence_score=0.90, source_page="page:1"),
        ExtractedFieldData(field_name="total_credits", value="90", confidence_score=0.93, source_page="page:2"),
        ExtractedFieldData(field_name="gpa", value="3.2", confidence_score=0.89, source_page="page:2"),
    ],
    DocumentType.UNIVERSITY_TRANSCRIPT: [
        ExtractedFieldData(field_name="institution_name", value="TRUONG DAI HOC XYZ", confidence_score=0.90, source_page="page:1"),
        ExtractedFieldData(field_name="total_credits", value="120", confidence_score=0.93, source_page="page:2"),
        ExtractedFieldData(field_name="gpa", value="3.5", confidence_score=0.89, source_page="page:2"),
    ],
}


class StubAiExtractionProvider(IAiExtractionProvider):
    async def classify_async(
        self, file_content: bytes | BinaryIO, content_type: str
    ) -> DocumentType:
        return DocumentType.UNKNOWN

    async def extract_async(
        self,
        file_content: bytes | BinaryIO,
        document_type: DocumentType,
        content_type: str = "image/jpeg",
    ) -> ExtractionResult:
        if document_type not in FIELDS_BY_TYPE:
            return ExtractionResult(
                success=False,
                fields=[],
                error_message="Unsupported document type for extraction",
            )

        return ExtractionResult(success=True, fields=FIELDS_BY_TYPE[document_type])
