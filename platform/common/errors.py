from enum import StrEnum


class ErrorCode(StrEnum):
    TARGET_NOT_ALLOWED = "TARGET_NOT_ALLOWED"
    CONNECTION_ERROR = "CONNECTION_ERROR"
    TIMEOUT = "TIMEOUT"
    INVALID_RESPONSE = "INVALID_RESPONSE"
    UNSUPPORTED_CAPABILITY = "UNSUPPORTED_CAPABILITY"
    OBSERVATION_UNAVAILABLE = "OBSERVATION_UNAVAILABLE"


class DataJourneyError(Exception):
    def __init__(self, code: ErrorCode, message: str):
        self.code = code
        super().__init__(message)
