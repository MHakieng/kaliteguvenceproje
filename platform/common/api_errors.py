from uuid import uuid4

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
