from pathlib import Path
from uuid import uuid4

import pytest
from apps.projections.models import CacheProfile, ProjectionState, SearchProfile
from config.settings.base import DATABASES as LOCAL_DATABASES
from django.contrib.auth.models import Group
from django.db import connections, router

ALIASES = ("default", "cache_db", "search_db")
pytestmark = pytest.mark.django_db(databases=ALIASES)


def test_aliases_use_distinct_local_files_and_isolated_test_databases():
    assert set(connections) == set(ALIASES)
    local_files = {Path(config["NAME"]).resolve() for config in LOCAL_DATABASES.values()}
    assert len(local_files) == 3
    assert {path.name for path in local_files} == {"primary.sqlite3", "cache.sqlite3", "search.sqlite3"}

    test_names = {connections[alias].settings_dict["NAME"] for alias in ALIASES}
    assert len(test_names) == 3
    assert all(name.startswith("file:") and "mode=memory" in name for name in test_names)


def test_migration_creates_only_tables_allowed_by_the_router():
    tables = {alias: set(connections[alias].introspection.table_names()) for alias in ALIASES}
    assert {"auth_group", "auth_user", "django_content_type", "django_migrations"} <= tables["default"]
    assert not {"projections_cacheprofile", "projections_searchprofile"} & tables["default"]
    assert tables["cache_db"] == {"projections_cacheprofile", "django_migrations"}
    assert tables["search_db"] == {"projections_searchprofile", "django_migrations"}


def test_projection_crud_and_tombstone_are_independent():
    entity_id = uuid4()
    cache = CacheProfile.objects.create(
        entity_id=entity_id, display_name="Cache", entity_version=1, state=ProjectionState.ACTIVE
    )
    search = SearchProfile.objects.create(
        entity_id=entity_id, display_name="Search", entity_version=2, state=ProjectionState.ACTIVE
    )

    cache.state = ProjectionState.DELETED
    cache.display_name = ""
    cache.entity_version = 3
    cache.save()
    assert SearchProfile.objects.filter(pk=entity_id).update(entity_version=4) == 1

    cache = CacheProfile.objects.get(pk=entity_id)
    search = SearchProfile.objects.get(pk=entity_id)
    assert (cache._state.db, cache.state, cache.entity_version) == ("cache_db", ProjectionState.DELETED, 3)
    assert (search._state.db, search.state, search.entity_version) == ("search_db", ProjectionState.ACTIVE, 4)
    assert cache.display_name == "" and search.display_name == "Search"
    assert cache.updated_at and search.updated_at
    assert Group.objects.create(name="primary-only")._state.db == "default"
    assert router.allow_relation(cache, CacheProfile(entity_id=uuid4()))
    assert not router.allow_relation(cache, search)
