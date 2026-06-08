from __future__ import annotations

from enum import Enum


class DocType(str, Enum):
    passport = "passport"
    id_card = "id_card"
    driver_license = "driver_license"


class JobStatus(str, Enum):
    pending = "pending"
    processing = "processing"
    done = "done"
    failed = "failed"


class Decision(str, Enum):
    approve = "approve"
    review = "review"
    reject = "reject"
    retake = "retake"


# Severity used to aggregate per-level decisions (each level has veto power):
# the most severe decision across levels wins.
DECISION_SEVERITY: dict[Decision, int] = {
    Decision.approve: 0,
    Decision.review: 1,
    Decision.retake: 2,
    Decision.reject: 3,
}


class IssueType(str, Enum):
    none = "none"
    ai_generated = "ai_generated"
    edited = "edited"
    recapture = "recapture"
    low_quality = "low_quality"


class AICallPurpose(str, Enum):
    country_detection = "country_detection"
    anti_fraud = "anti_fraud"
    extraction = "extraction"


class FieldType(str, Enum):
    string = "string"
    date = "date"
    number = "number"
    enum = "enum"
