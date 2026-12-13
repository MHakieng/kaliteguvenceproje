import errno
import os
from contextlib import contextmanager
from pathlib import Path
from time import sleep
from uuid import uuid4

from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from ...services.orchestrator import execute_run
from ...services.scheduler import claim_next_run


@contextmanager
def worker_lock():
    database = connection.settings_dict["NAME"]
    if connection.creation.is_in_memory_db(database):
        yield
        return
    lock_path = Path(f"{Path(database).resolve()}-worker.lock")
    with lock_path.open("a+b") as lock:
        lock.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            if exc.errno not in {errno.EACCES, errno.EAGAIN, errno.EDEADLK}:
                raise
            raise CommandError("A test worker already holds the lock for this database.") from None
        yield


class Command(BaseCommand):
    help = "Claim queued DataJourney runs and recover expired run leases."
    requires_migrations_checks = True

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Check the queue once and exit.")

    def handle(self, *args, **options):
        worker_id = str(uuid4())
        try:
            with worker_lock():
                self.stdout.write(f"Test worker started: {worker_id}")
                while True:
                    run, expired = claim_next_run(worker_id)
                    if expired:
                        self.stdout.write(f"Recovered {expired} expired run lease(s).")
                    if run is not None:
                        self.stdout.write(f"Run {run.pk}: PREPARING")
                        execute_run(run, worker_id)
                        run.refresh_from_db()
                        reason = f" ({run.terminal_reason})" if run.terminal_reason else ""
                        self.stdout.write(f"Run {run.pk}: {run.execution_state}{reason}")
                    elif options["once"]:
                        self.stdout.write("No run claimed.")
                    if options["once"]:
                        break
                    if run is None:
                        sleep(0.5)
        except KeyboardInterrupt:
            self.stdout.write("Test worker stopped.")
