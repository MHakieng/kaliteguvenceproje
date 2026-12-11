from .base import *
from .base import DATABASES as LOCAL_DATABASES

SECRET_KEY = "sut_reference-tests-only"
ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]

DATABASES = {
    alias: {**config, "NAME": ":memory:"}
    for alias, config in LOCAL_DATABASES.items()
}
