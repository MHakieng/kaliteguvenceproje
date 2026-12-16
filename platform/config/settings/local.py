import os

from django.core.management.utils import get_random_secret_key

from .base import *

SECRET_KEY = os.environ.get("PLATFORM_DJANGO_SECRET_KEY") or get_random_secret_key()
DEBUG = os.environ.get("DJANGO_DEBUG", "False").lower() == "true"
MINIMAL_FAILURE_STORY_ENABLED = os.environ.get("MINIMAL_FAILURE_STORY_ENABLED", "False").lower() == "true"
MINIMAL_FAILURE_STORY_MAX_ATTEMPTS = int(os.environ.get("MINIMAL_FAILURE_STORY_MAX_ATTEMPTS", "12"))
LLM_POLICY_SUGGESTIONS_ENABLED = os.environ.get("LLM_POLICY_SUGGESTIONS_ENABLED", "False").lower() == "true"
SERVE_LOCAL_STATIC_FILES = os.environ.get("SERVE_LOCAL_STATIC_FILES", "True").lower() == "true"
ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host.strip()
]
