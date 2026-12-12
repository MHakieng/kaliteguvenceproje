from datetime import datetime
from uuid import UUID, uuid4, uuid5

from django.core.exceptions import ValidationError as ModelValidationError
from rest_framework import exceptions, status
from rest_framework.parsers import JSONParser
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.outbox.models import EventType, OutboxEvent

from .models import ProfileRecord
from .serializers import ProfileInputSerializer, ProfileSerializer
from .services.profile_service import (
    create_profile,
    delete_profile,
    get_active_profile,
    update_profile,
)


class Conflict(exceptions.APIException):
    status_code = status.HTTP_409_CONFLICT


class ProfileView(APIView):
    parser_classes = (JSONParser,)
    renderer_classes = (JSONRenderer,)

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        try:
            self.run_id = UUID(request.headers.get("X-Run-ID", ""))
        except ValueError:
            raise exceptions.ValidationError({"X-Run-ID": "A valid run UUID is required."}) from None
        correlation = request.headers.get("X-Correlation-ID")
        if correlation is not None and (not correlation.strip() or len(correlation) > 128):
            raise exceptions.ValidationError({"X-Correlation-ID": "Use 1–128 characters."})
        self.correlation_id = correlation or str(uuid4())

    def handle_exception(self, exc):
        if isinstance(exc, ProfileRecord.DoesNotExist):
            exc = exceptions.NotFound("Profile was not found.", code="profile_not_found")
        elif isinstance(exc, ModelValidationError):
            if getattr(exc, "code", None) == "profile_deleted":
                exc = Conflict("Deleted profiles cannot be updated.", code="profile_deleted")
            else:
                exc = exceptions.ValidationError(exc.message_dict if hasattr(exc, "error_dict") else exc.messages)
        response = super().handle_exception(exc)
        code = exc.get_codes() if isinstance(exc, exceptions.APIException) else "invalid_request"
        response.data = {
            "error": {
                "code": code if isinstance(code, str) else "validation_error",
                "details": response.data,
            }
        }
        return response

    def result(self, data, status_code=status.HTTP_200_OK):
        return Response(data, status=status_code, headers={"X-Correlation-ID": self.correlation_id})

    def creation_event(self, profile_id):
        return OutboxEvent.objects.filter(
            entity_id=profile_id, entity_version=1, event_type=EventType.USER_CREATED, run_id=self.run_id
        ).first()


class ProfileCreateView(ProfileView):
    def post(self, request):
        serializer = ProfileInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        fields = serializer.validated_data
        key = request.headers.get("Idempotency-Key")
        profile_id = None
        if key is not None:
            try:
                profile_id = uuid5(self.run_id, str(UUID(key)))
            except ValueError:
                raise exceptions.ValidationError({"Idempotency-Key": "Use a UUID."}) from None
        try:
            profile = create_profile(
                **fields, profile_id=profile_id, run_id=self.run_id, correlation_id=self.correlation_id
            )
        except ModelValidationError as exc:
            errors = getattr(exc, "error_dict", {}).get("id", ())
            if profile_id is None or not any(error.code == "duplicate" for error in errors):
                raise
            event = self.creation_event(profile_id)
            if event is None or any(event.payload_json[name] != value for name, value in fields.items()):
                raise Conflict("Idempotency key is already associated with another request.", code="idempotency_conflict")
            snapshot = event.payload_json
            profile = dict(snapshot, id=snapshot["entity_id"])
            for field in ("created_at", "updated_at"):
                profile[field] = datetime.fromisoformat(profile[field])
            return self.result(ProfileSerializer(profile).data)
        return self.result(ProfileSerializer(profile).data, status.HTTP_201_CREATED)


class ProfileDetailView(ProfileView):
    def require_owned(self, profile_id):
        if self.creation_event(profile_id) is None:
            raise ProfileRecord.DoesNotExist

    def get(self, request, profile_id):
        self.require_owned(profile_id)
        return self.result(ProfileSerializer(get_active_profile(profile_id)).data)

    def patch(self, request, profile_id):
        self.require_owned(profile_id)
        if "Idempotency-Key" in request.headers:
            raise exceptions.ValidationError({"Idempotency-Key": "This header is only supported on POST."})
        serializer = ProfileInputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        profile = update_profile(
            profile_id, **serializer.validated_data, run_id=self.run_id, correlation_id=self.correlation_id
        )
        return self.result(ProfileSerializer(profile).data)

    def delete(self, request, profile_id):
        self.require_owned(profile_id)
        profile = delete_profile(profile_id, run_id=self.run_id, correlation_id=self.correlation_id)
        return self.result({
            "id": str(profile.pk),
            "entity_version": profile.entity_version,
            "lifecycle_state": profile.lifecycle_state,
            "scope": "primary_and_outbox",
        })
