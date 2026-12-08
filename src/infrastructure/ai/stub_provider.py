from typing import BinaryIO
from src.application.interfaces.ai import ExtractedFieldData, ExtractionResult, IAiExtractionProvider
from src.domain.enums import DocumentType, FieldLegibility

FIELDS_BY_TYPE: dict[DocumentType, list[ExtractedFieldData]] = {
    DocumentType.BIRTH_CERTIFICATE: [
        ExtractedFieldData(field_name="surname_and_middle_name", value="NGUYEN VAN", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="given_name", value="A", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="date_of_birth", value="10/05/1999", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="place_of_birth", value="HA NOI", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="gender", value="Nam", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="ethnicity", value="Kinh", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="religion", value="Không", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="father_name", value="NGUYEN VAN B", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="father_birth_year", value="1970", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="mother_name", value="TRAN THI C", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="mother_birth_year", value="1973", legibility=FieldLegibility.CLEAR, source_page="page:1"),
    ],
    DocumentType.NATIONAL_ID: [
        ExtractedFieldData(field_name="surname_and_middle_name", value="NGUYEN VAN", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="given_name", value="A", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="date_of_birth", value="10/05/1999", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="gender", value="Nam", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="id_number", value="001099000000", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="issue_date", value="15/03/2021", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="issuing_authority", value="CUC CSQL HKTT VA DLQG VE DAN CU", legibility=FieldLegibility.CLEAR, source_page="page:1"),
    ],
    DocumentType.HIGH_SCHOOL_DIPLOMA: [
        ExtractedFieldData(field_name="institution_name", value="TRUONG THPT ABC", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="diploma_number", value="S001234", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="registry_number", value="123/2022", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="issue_date", value="20/07/2022", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="graduation_year", value="2022", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="exam_session", value="2022", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="exam_council", value="HOI DONG THI TINH HA NOI", legibility=FieldLegibility.CLEAR, source_page="page:1"),
    ],
    DocumentType.COLLEGE_DIPLOMA: [
        ExtractedFieldData(field_name="institution_name", value="TRUONG CAO DANG XYZ", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="diploma_number", value="S005678", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="registry_number", value="456/2024", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="issue_date", value="15/08/2024", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="graduation_year", value="2024", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="major", value="CONG NGHE THONG TIN", legibility=FieldLegibility.CLEAR, source_page="page:1"),
    ],
    DocumentType.UNIVERSITY_DIPLOMA: [
        ExtractedFieldData(field_name="institution_name", value="TRUONG DAI HOC XYZ", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="diploma_number", value="S009999", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="registry_number", value="789/2024", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="issue_date", value="20/11/2024", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="graduation_year", value="2024", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="major", value="QUAN TRI KINH DOANH", legibility=FieldLegibility.CLEAR, source_page="page:1"),
    ],
    DocumentType.HIGH_SCHOOL_TRANSCRIPT: [
        ExtractedFieldData(field_name="grade10_Toán", value="8.0", legibility=FieldLegibility.CLEAR, source_page="page:1"),
        ExtractedFieldData(field_name="grade11_Toán", value="8.1", legibility=FieldLegibility.CLEAR, source_page="page:2"),
        ExtractedFieldData(field_name="grade12_Toán", value="8.2", legibility=FieldLegibility.CLEAR, source_page="page:3"),
        ExtractedFieldData(field_name="grade12_Ngữ văn", value="7.8", legibility=FieldLegibility.CLEAR, source_page="page:3"),
    ],
    DocumentType.COLLEGE_TRANSCRIPT: [
        ExtractedFieldData(field_name="total_credits", value="90", legibility=FieldLegibility.CLEAR, source_page="page:2"),
        ExtractedFieldData(field_name="gpa", value="3.2", legibility=FieldLegibility.CLEAR, source_page="page:2"),
    ],
    DocumentType.UNIVERSITY_TRANSCRIPT: [
        ExtractedFieldData(field_name="total_credits", value="120", legibility=FieldLegibility.CLEAR, source_page="page:2"),
        ExtractedFieldData(field_name="gpa", value="3.5", legibility=FieldLegibility.CLEAR, source_page="page:2"),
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
