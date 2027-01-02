#!/bin/sh
# Container entrypoint. Runs as a non-root user.
# Migrations are NOT run here by default: with several replicas they race each other.
# Run them once per release as a separate job:  python manage.py migrate --noinput
# Set RUN_MIGRATIONS=1 only for single-instance environments (local, demo).
set -e

echo "Starting VehicAid backend"

if [ "${RUN_MIGRATIONS:-0}" = "1" ]; then
    echo "Running migrations (RUN_MIGRATIONS=1)"
    python manage.py migrate --noinput
fi

# Static files are collected at image build time; this is a no-op if already done.
python manage.py collectstatic --noinput >/dev/null 2>&1 || echo "collectstatic skipped"

# Superuser is created ONLY when all three variables are provided. No default password exists.
if [ -n "${DJANGO_SUPERUSER_USERNAME:-}" ] && [ -n "${DJANGO_SUPERUSER_EMAIL:-}" ] && [ -n "${DJANGO_SUPERUSER_PASSWORD:-}" ]; then
    python manage.py shell -c "
from django.contrib.auth import get_user_model
import os
User = get_user_model()
name = os.environ['DJANGO_SUPERUSER_USERNAME']
if not User.objects.filter(username=name).exists():
    User.objects.create_superuser(name, os.environ['DJANGO_SUPERUSER_EMAIL'], os.environ['DJANGO_SUPERUSER_PASSWORD'])
    print('Superuser created:', name)
"
fi

exec "$@"
