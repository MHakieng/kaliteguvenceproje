import json
from hashlib import sha256
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, Max

from ..models import LifecyclePolicy, PolicyRevision


def create_revision(policy_id: UUID, definition: dict) -> PolicyRevision:
    """Freeze a JSON snapshot and activate it in the same transaction."""
    if not isinstance(definition, dict):
        raise ValidationError("Policy definition must be a JSON object.")
    try:
        canonical = json.dumps(
            definition, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        )
        digest = sha256(canonical.encode("utf-8")).hexdigest()
    except (TypeError, ValueError, OverflowError, RecursionError):
        raise ValidationError("Policy definition must contain JSON values.") from None

    with transaction.atomic():
        policy = LifecyclePolicy.objects.filter(pk=policy_id)
        # Take SQLite's write lock before reading the next version.
        if not policy.update(name=F("name")):
            raise LifecyclePolicy.DoesNotExist
        version = PolicyRevision.objects.filter(policy_id=policy_id).aggregate(latest=Max("version"))["latest"]
        revision = PolicyRevision.objects.create(
            policy_id=policy_id, version=(version or 0) + 1,
            definition_json=json.loads(canonical), definition_hash=digest,
        )
        policy.update(active_revision=revision)
    return revision
