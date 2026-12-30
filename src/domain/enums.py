from enum import Enum, IntEnum


class DocumentType(IntEnum):
    UNKNOWN = 0
    BIRTH_CERTIFICATE = 3
    NATIONAL_ID = 4
    HIGH_SCHOOL_DIPLOMA = 5
    COLLEGE_DIPLOMA = 6
    UNIVERSITY_DIPLOMA = 7
    HIGH_SCHOOL_TRANSCRIPT = 8
    COLLEGE_TRANSCRIPT = 9
    UNIVERSITY_TRANSCRIPT = 10


class ProcessingStatus(IntEnum):
    UPLOADED = 0
    AI_PROCESSED = 1
    STUDENT_REVIEWED = 2
    SUBMITTED = 3
    STAFF_VERIFIED = 4
    APPROVED = 5
    REJECTED = 6
    EXTRACTION_FAILED = 7


class ExtractionStage(IntEnum):
    PENDING = 0
    CLASSIFYING = 1
    EXTRACTING = 2
    NORMALIZING = 3
    COMPLETE = 4
    FAILED = 5


class FieldLegibility(str, Enum):
    CLEAR = "clear"
    UNCERTAIN = "uncertain"
    NOT_FOUND = "not_found"


class FieldReviewStatus(str, Enum):
    VALID = "valid"
    NEEDS_REVIEW = "needs_review"
    MISSING = "missing"
    OVERRIDDEN = "overridden"


class CrmSyncStatus(IntEnum):
    PENDING = 0
    IN_PROGRESS = 1
    SUCCESS = 2
    FAILED = 3
