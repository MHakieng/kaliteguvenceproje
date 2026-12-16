#!/usr/bin/env bash
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
python="$root/.venv/bin/python"
ruff="$root/.venv/bin/ruff"

if [[ ! -x "$python" ]]; then
  echo ".venv/bin/python bulunamadı; önce scripts/local.py setup çalıştırın." >&2
  exit 1
fi

cd "$root"
echo "P0 toolchain"
"$python" -m pytest -q tests

for project in platform sut_reference sut_secondary; do
  echo "P0 pytest: $project"
  "$python" -m pytest -q -o "pythonpath=$project" --ds=config.settings.test "$project"
  echo "Django check: $project"
  "$python" "$project/manage.py" check --settings=config.settings.test
  echo "Migration drift: $project"
  "$python" "$project/manage.py" makemigrations --check --dry-run --settings=config.settings.test
done

echo "Ruff"
"$ruff" check .
echo "Whitespace diff"
git diff --check
echo "P0 doğrulama kapısı başarılı."
