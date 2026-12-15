#!/bin/sh
set -eu

if [ -f /run/secrets/pg_password ]; then
  PG_PW="$(tr -d '\r\n' < /run/secrets/pg_password)"
  export DATABASE_URL="postgresql+asyncpg://app:${PG_PW}@db:5432/ideaboard"
fi

alembic upgrade head
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers
