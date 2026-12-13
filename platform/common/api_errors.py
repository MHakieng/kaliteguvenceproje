from uuid import uuid4

from rest_framework.exceptions import APIException, ErrorDetail
from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None

    details = response.data
    detail = details.get("detail") if isinstance(details, dict) else None
    response.data = {
        "error": {
            "code": getattr(detail, "code", "validation_error").upper(),
            "message": str(detail) if isinstance(detail, str) else "Request validation failed.",
            "details": {key: value for key, value in details.items() if key != "detail"}
            if isinstance(detail, str) else details,
        },
        "request_id": str(uuid4()),
    }
    return response

class ScenarioCapabilityError(APIException):
    status_code = 422

    def __init__(self, plan):
        super().__init__({
            "detail": ErrorDetail("Target does not support this scenario.", code=plan.reason_code),
            "missing_capabilities": [capability.value for capability in plan.missing_capabilities],
            "required_mode": plan.required_mode,
        })


class ScenarioCapabilitiesUnavailable(APIException):
    status_code = 503
    default_detail = "A successful target connection check is required."
    default_code = "target_capabilities_unavailable"
