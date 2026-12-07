#!/bin/sh

# ======================================================
# TROCA PARA O USUÁRIO SEM PRIVILÉGIOS
# ======================================================
# Como root: o volume de estáticos pode ter sido criado por root em
# deploys antigos. Ajusta o dono e reinicia este script como "app".
if [ "$(id -u)" = "0" ]; then
  chown -R app:app /app/staticfiles
  exec setpriv --reuid=app --regid=app --init-groups "$0" "$@"
fi

# ======================================================
# AGUARDA DATABASE
# ======================================================

# Padrão: serviço "db" do docker-compose. Sobrescreva com DB_WAIT_HOST.
DB_HOST="${DB_WAIT_HOST:-db}"
DB_PORT="${DB_WAIT_PORT:-5432}"

echo "Aguardando PostgreSQL em $DB_HOST:$DB_PORT..."

while ! nc -z "$DB_HOST" "$DB_PORT"; do
  sleep 1
done

echo "PostgreSQL iniciado."

# Interrompe o deploy se migrate/collectstatic falharem.
set -e

# ======================================================
# DJANGO
# ======================================================
# DJANGO_SETTINGS_MODULE vem do Dockerfile (config.settings.prod).

# collectstatic primeiro: gera o manifest dos arquivos estáticos,
# que as settings de produção exigem.
python manage.py collectstatic --noinput

python manage.py migrate --noinput

# Cria o superusuário só se DJANGO_SUPERUSER_* estiverem no .env
python manage.py create_admin

# Páginas em cache (Redis) ainda têm o HTML do deploy anterior.
# Uma falha aqui não deve impedir o site de subir.
python manage.py clear_cache || echo "Aviso: não foi possível limpar o cache."

# ======================================================
# GUNICORN
# ======================================================

exec gunicorn config.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers "${GUNICORN_WORKERS:-3}" \
    --timeout 120 \
    --access-logfile - \
    --error-logfile -
