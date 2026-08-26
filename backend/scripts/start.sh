#!/usr/bin/env sh
set -eu

printf '%s\n' '[bootstrap] Applying pending database migrations.'
if alembic upgrade head; then
  printf '%s\n' '[bootstrap] Database migrations completed successfully.'
else
  printf '%s\n' '[bootstrap] Database migrations failed; API startup aborted.' >&2
  exit 1
fi

printf '%s\n' '[bootstrap] Synchronizing configured demo accounts.'
if python -m app.cli sync-demo-accounts; then
  :
else
  printf '%s\n' '[bootstrap] Demo account synchronization failed; API startup aborted.' >&2
  exit 1
fi

exec uvicorn app.main:app \
  --host 0.0.0.0 \
  --port "${PORT:-8000}" \
  --proxy-headers \
  --forwarded-allow-ips "${FORWARDED_ALLOW_IPS:-127.0.0.1}"
