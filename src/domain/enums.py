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


class ExtractionStage(IntEnum):
    PENDING = 0
    CLASSIFYING = 1
    EXTRACTING = 2
    NORMALIZING = 3
    COMPLETE = 4
    FAILED = 5


class ConfidenceLevel(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


class CrmSyncStatus(IntEnum):
    PENDING = 0
    IN_PROGRESS = 1
    SUCCESS = 2
    FAILED = 3
