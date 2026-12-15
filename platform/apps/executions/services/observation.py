from dataclasses import replace

from common.clocks import deadline_reached, elapsed_ms, monotonic_now_ns, utc_now
from common.errors import DataJourneyError, ErrorCode
from common.schemas import Availability, EntityState, NormalizedObservation

TRANSIENT_OBSERVATION_ERRORS = {ErrorCode.CONNECTION_ERROR, ErrorCode.TIMEOUT, ErrorCode.OBSERVATION_UNAVAILABLE}


def capture_observations(
    adapter, entity, components, run_id, *, read: bool, run_started_ns: int, deadline: int,
    clock=monotonic_now_ns, wall_clock=utc_now,
) -> tuple[list[NormalizedObservation], str]:
    observations = []
    error_code = ""
    for component in components:
        if deadline_reached(deadline, clock()):
            break
        try:
            observed = (
                adapter.read_entity(entity, run_id=run_id) if read
                else adapter.observe_component(entity, component, run_id=run_id)
            )
        except DataJourneyError as exc:
            if exc.code == ErrorCode.TIMEOUT and deadline_reached(deadline, clock()):
                break
            if exc.code not in TRANSIENT_OBSERVATION_ERRORS:
                return observations, exc.code.value
            error_code = exc.code.value
            observed = NormalizedObservation(
                run_id, entity.entity_id, component, wall_clock(), 0, Availability.UNAVAILABLE, EntityState.UNKNOWN,
            )
        observations.append(replace(observed, elapsed_ms=elapsed_ms(run_started_ns, clock())))
    return observations, error_code


def condition_matches(condition, observations, components, entity, *, deleted: bool) -> bool:
    if len(observations) != len(components) or any(row.availability != Availability.AVAILABLE for row in observations):
        return False
    if condition == "ENTITY_ABSENT":
        return observations[0].state == EntityState.ABSENT
    if condition in ("SEARCH_DELETED", "CACHE_DELETED"):
        deleted = True
    for row in observations:
        if deleted and row.state == EntityState.ABSENT:
            continue
        if row.state != (EntityState.DELETED if deleted else EntityState.ACTIVE):
            return False
        if entity.entity_version is not None and row.entity_version != entity.entity_version:
            return False
    return True
