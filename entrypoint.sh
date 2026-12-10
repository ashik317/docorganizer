#!/bin/sh
# Container start script. The web container sets RUN_MIGRATIONS=1 so only it migrates the database.
set -e

if [ "$RUN_MIGRATIONS" = "1" ]; then
  echo "Applying database migrations..."
  python manage.py migrate --noinput
  echo "Collecting static files..."
  python manage.py collectstatic --noinput > /dev/null

  # Optional: create an admin user on first start
  if [ -n "$DJANGO_SUPERUSER_EMAIL" ] && [ -n "$DJANGO_SUPERUSER_PASSWORD" ]; then
    python manage.py createsuperuser --noinput --email "$DJANGO_SUPERUSER_EMAIL" 2>/dev/null \
      && echo "Superuser $DJANGO_SUPERUSER_EMAIL created" || true
  fi
fi

exec "$@"
