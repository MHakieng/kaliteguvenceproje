from django.db import models


class ProjectionState(models.TextChoices):
    ACTIVE = "ACTIVE", "Active"
    DELETED = "DELETED", "Deleted"


class CacheProfile(models.Model):
    entity_id = models.UUIDField(primary_key=True)
    display_name = models.CharField(max_length=150, blank=True)
    entity_version = models.PositiveIntegerField()
    state = models.CharField(max_length=7, choices=ProjectionState.choices)
    updated_at = models.DateTimeField(auto_now=True)


class SearchProfile(models.Model):
    entity_id = models.UUIDField(primary_key=True)
    display_name = models.CharField(max_length=150, blank=True)
    entity_version = models.PositiveIntegerField()
    state = models.CharField(max_length=7, choices=ProjectionState.choices)
    updated_at = models.DateTimeField(auto_now=True)
