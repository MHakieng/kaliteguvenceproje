"""Set up and run the three DataJourney development services locally."""

import argparse
import json
import os
import re
import socket
import subprocess
import sys
import time
from contextlib import ExitStack
from http.client import HTTPConnection, HTTPException
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"
SERVICES = {
    "platform": "PLATFORM_PORT",
    "sut_reference": "SUT_REFERENCE_PORT",
    "sut_secondary": "SUT_SECONDARY_PORT",
}
ENV_FILE = ROOT / ".env"
REFERENCE_DATABASES = ("default", "cache_db", "search_db")
VENV_PYTHON = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def load_environment():
    if not ENV_FILE.is_file():
        raise RuntimeError(".env bulunamadı. Önce scripts/local.py setup komutunu çalıştırın.")

    values = {}
    for number, line in enumerate(ENV_FILE.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        key = key.strip()
        if not separator or not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", key):
            raise RuntimeError(f".env satır {number}: ANAHTAR=DEĞER biçimi bekleniyor.")
        values[key] = value.strip()

    env = values | os.environ.copy()
    if env.get("DJANGO_DEBUG", "").lower() not in {"true", "false"}:
        raise RuntimeError("DJANGO_DEBUG için True veya False tanımlayın.")
    hosts = env.get("DJANGO_ALLOWED_HOSTS", "").split(",")
    if HOST not in {host.strip() for host in hosts}:
        raise RuntimeError(f"DJANGO_ALLOWED_HOSTS içinde {HOST} bulunmalı.")

    ports = {}
    for service, key in SERVICES.items():
        value = env.get(key, "")
        if not re.fullmatch(r"[0-9]{1,5}", value) or not 1 <= int(value) <= 65535:
            raise RuntimeError(f"{key} için 1–65535 arasında bir port tanımlayın.")
        port = int(value)
        if port in ports.values():
            raise RuntimeError(f"{key} portu ({port}) başka bir servise atanmış.")
        ports[service] = port
    return env, ports


def run(command, label, **kwargs):
    result = subprocess.run(command, check=False, **kwargs)
    if result.returncode:
        raise RuntimeError(f"{label} başarısız (çıkış kodu {result.returncode}).")


def python_version():
    return (ROOT / ".python-version").read_text(encoding="utf-8").strip()


def require_venv():
    if not VENV_PYTHON.is_file():
        raise RuntimeError(".venv bulunamadı. Önce scripts/local.py setup komutunu çalıştırın.")
    expected = python_version()
    actual = subprocess.check_output([VENV_PYTHON, "--version"], text=True).strip()
    if actual != f"Python {expected}":
        raise RuntimeError(f".venv için Python {expected} gerekli. Bulunan: {actual}.")


def manage_command(*args):
    return [VENV_PYTHON, "manage.py", *args, "--settings=config.settings.local"]


def migrate_databases(service, env, action, *args):
    aliases = REFERENCE_DATABASES if service == "sut_reference" else ("default",)
    for alias in aliases:
        run(
            manage_command("migrate", "--database", alias, *args),
            f"{service}/{alias} {action}",
            cwd=ROOT / service,
            env=env,
        )


def setup():
    if not ENV_FILE.exists():
        template = (ROOT / ".env.example").read_text(encoding="utf-8")
        try:
            with ENV_FILE.open("x", encoding="utf-8") as handle:
                handle.write(template)
        except FileExistsError:
            pass

    env, _ = load_environment()
    if not VENV_PYTHON.is_file():
        expected = python_version()
        actual = ".".join(str(part) for part in sys.version_info[:3])
        if actual != expected:
            raise RuntimeError(f".venv oluşturmak için Python {expected} gerekli. Bulunan: {actual}.")
        run([sys.executable, "-m", "venv", ROOT / ".venv"], "Sanal ortam oluşturma")

    require_venv()
    run([VENV_PYTHON, "-m", "pip", "install", "-r", "requirements.txt"], "Bağımlılık kurulumu", cwd=ROOT)
    run([VENV_PYTHON, "-m", "pip", "check"], "Bağımlılık kontrolü", cwd=ROOT)
    for service in SERVICES:
        print(f"{service} — Django kontrolü ve migration", flush=True)
        run(manage_command("check"), f"{service} check", cwd=ROOT / service, env=env)
        migrate_databases(service, env, "migrate", "--noinput")
    print("Yerel kurulum tamamlandı.")


def check_ports(ports):
    for service, port in ports.items():
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            if os.name == "nt":
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            else:
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                listener.bind((HOST, port))
            except OSError as error:
                raise RuntimeError(f"{service}: {HOST}:{port} kullanılamıyor ({error}).") from error


def health(service, port):
    url = f"http://{HOST}:{port}/health/"
    connection = HTTPConnection(HOST, port, timeout=1)
    try:
        connection.request("GET", "/health/", headers={"Accept": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(f"{url}: HTTP {response.status} (beklenen 200).")
        try:
            payload = json.loads(response.read())
        except (ValueError, UnicodeError) as error:
            raise RuntimeError(f"{url}: geçerli JSON yanıtı alınamadı.") from error
        if not isinstance(payload, dict) or payload.get("status") != "ok" or payload.get("service") != service:
            raise RuntimeError(f"{url}: {service} servis kimliği veya health durumu doğrulanamadı.")
    except (OSError, HTTPException) as error:
        raise RuntimeError(f"{url}: bağlantı başarısız ({error}).") from error
    finally:
        connection.close()
    return f"{url} -> HTTP 200 ({service})"


def check_processes(processes, ports):
    for service, process in processes.items():
        code = process.poll()
        if code is not None:
            address = f" ({HOST}:{ports[service]})" if service in ports else ""
            raise RuntimeError(f"{service}{address} kapandı (çıkış kodu {code}).")


def wait_for_health(processes, ports):
    deadline = time.monotonic() + 15
    while True:
        check_processes(processes, ports)
        try:
            return [health(service, port) for service, port in ports.items()]
        except RuntimeError as error:
            if time.monotonic() >= deadline:
                raise RuntimeError(f"Servisler hazır olmadı. {error}") from error
            time.sleep(0.2)


def stop_process(process):
    if process.poll() is None:
        process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def server_options(env):
    if os.name != "nt":
        return VENV_PYTHON, env, {"start_new_session": True}

    # The Windows venv launcher spawns another process. Start that interpreter
    # directly so the supervisor owns the actual server's process handle.
    executable = json.loads(
        subprocess.check_output(
            [VENV_PYTHON, "-c", "import json, sys; print(json.dumps(sys._base_executable))"],
            text=True,
        )
    )
    return (
        executable,
        env | {"__PYVENV_LAUNCHER__": str(VENV_PYTHON)},
        {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP},
    )


def start(env, ports, *, worker=False):
    require_venv()
    check_ports(ports)
    for service in SERVICES:
        migrate_databases(
            service, env, "migration kontrolü. Önce scripts/local.py setup komutunu çalıştırın", "--check"
        )

    processes = {}
    executable, server_env, process_options = server_options(env)
    try:
        with ExitStack() as stack:
            for service, port in ports.items():
                command = manage_command("runserver", f"{HOST}:{port}", "--noreload")
                command[0] = executable
                process = subprocess.Popen(
                    command,
                    cwd=ROOT / service,
                    env=server_env,
                    **process_options,
                )
                stack.callback(stop_process, process)
                processes[service] = process
            if worker:
                command = manage_command("run_test_worker")
                command[0] = executable
                process = subprocess.Popen(command, cwd=ROOT / "platform", env=server_env, **process_options)
                stack.callback(stop_process, process)
                processes["worker"] = process
            for result in wait_for_health(processes, ports):
                print(result, flush=True)
            print("Üç servis hazır. Durdurmak için Ctrl+C.", flush=True)
            while True:
                check_processes(processes, ports)
                time.sleep(0.2)
    except KeyboardInterrupt:
        print("Başlatılan servisler durduruldu.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("setup", "start", "smoke"))
    parser.add_argument("--worker", action="store_true", help="Start the platform test worker with the HTTP services.")
    options = parser.parse_args()
    command = options.command
    if options.worker and command != "start":
        parser.error("--worker requires start")
    try:
        if command == "setup":
            setup()
        else:
            env, ports = load_environment()
            if command == "start":
                start(env, ports, worker=options.worker)
            else:
                results = [health(service, port) for service, port in ports.items()]
                print(*results, sep="\n")
    except (OSError, UnicodeError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"Hata: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("İşlem iptal edildi.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
