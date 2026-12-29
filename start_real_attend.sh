#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

echo "================================================================"
echo "  Sharnbasva University — Real-Attend Smart QR Attendance"
echo "================================================================"

PYTHON_BIN="python3"
if [[ -x ".venv/bin/python" ]]; then
  PYTHON_BIN=".venv/bin/python"
fi

if ! "${PYTHON_BIN}" -c "import django, qrcode, PIL" >/dev/null 2>&1; then
  echo "Installing required Python packages from requirements.txt..."
  "${PYTHON_BIN}" -m pip install -r requirements.txt
fi

export DJANGO_DEBUG="${DJANGO_DEBUG:-True}"
# Local demo simulator enabled strictly on local launcher only
export DEMO_MODE="${DEMO_MODE:-True}"
export DJANGO_SESSION_COOKIE_SECURE="${DJANGO_SESSION_COOKIE_SECURE:-False}"
export DJANGO_CSRF_COOKIE_SECURE="${DJANGO_CSRF_COOKIE_SECURE:-False}"
export DJANGO_USE_LOCMEM_CACHE="${DJANGO_USE_LOCMEM_CACHE:-False}"
export PORT="${PORT:-8080}"

"${PYTHON_BIN}" manage.py createcachetable >/dev/null 2>&1 || true
"${PYTHON_BIN}" manage.py migrate --noinput
"${PYTHON_BIN}" manage.py create_demo_accounts

echo
echo "================================================================"
echo "  Local server starting on http://127.0.0.1:${PORT}/"
echo "  Generated credentials are stored ONLY in local_secrets/"
echo "================================================================"
echo
exec "${PYTHON_BIN}" manage.py runserver "0.0.0.0:${PORT}"
