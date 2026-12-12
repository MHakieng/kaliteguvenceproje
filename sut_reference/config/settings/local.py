import os

from django.core.management.utils import get_random_secret_key

from .base import *

SECRET_KEY = os.environ.get("SUT_REFERENCE_DJANGO_SECRET_KEY") or get_random_secret_key()
DEBUG = os.environ.get("DJANGO_DEBUG", "False").lower() == "true"
LOCAL_TEST_MODE = os.environ.get("LOCAL_TEST_MODE", "False").lower() == "true"
SUT_REFERENCE_TEST_TOKEN = os.environ.get("SUT_REFERENCE_TEST_TOKEN", "")
SUT_REFERENCE_PORT = os.environ.get("SUT_REFERENCE_PORT", "8001")
ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host.strip()
]
