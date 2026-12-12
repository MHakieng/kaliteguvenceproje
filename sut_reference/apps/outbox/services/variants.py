from enum import StrEnum

from apps.projections.models import ProjectionState

from ..models import EventType


class ConsumerVariant(StrEnum):
    STALE_UPDATE_AFTER_DELETE = "stale_update_after_delete"
    IGNORE_VERSION_ON_UPDATE = "ignore_version_on_update"


def stale_update_target(variant: ConsumerVariant | None, event_type: EventType) -> ProjectionState | None:
    if event_type != EventType.PROFILE_UPDATED:
        return None
    if variant == ConsumerVariant.STALE_UPDATE_AFTER_DELETE:
        return ProjectionState.DELETED
    if variant == ConsumerVariant.IGNORE_VERSION_ON_UPDATE:
        return ProjectionState.ACTIVE
    return None
