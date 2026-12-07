FROM python:3.12-slim

# ======================================================
# ENV
# ======================================================

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Garante que migrate/collectstatic (manage.py) usem as mesmas
# settings do Gunicorn (wsgi.py). Pode ser sobrescrito pelo .env.
ENV DJANGO_SETTINGS_MODULE=config.settings.prod


# ======================================================
# SYSTEM DEPENDENCIES
# ======================================================

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    gcc \
    netcat-openbsd \
    gettext \
    && rm -rf /var/lib/apt/lists/*

# ======================================================
# WORKDIR
# ======================================================

WORKDIR /app

ENV PYTHONPATH=/app

# ======================================================
# DEPENDENCIES
# ======================================================

COPY requirements.txt .

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# ======================================================
# PROJECT
# ======================================================

COPY . .

# ======================================================
# ENTRYPOINT
# ======================================================

COPY entrypoint.sh /entrypoint.sh

RUN chmod +x /entrypoint.sh

# ======================================================
# USUÁRIO SEM PRIVILÉGIOS
# ======================================================
# O entrypoint começa como root só para ajustar o dono do volume de
# estáticos e depois roda o Django/Gunicorn como "app" (setpriv).
# Se alguém explorar a aplicação, não ganha root no container.

RUN useradd --create-home --uid 10001 app \
    && mkdir -p /app/staticfiles \
    && chown -R app:app /app

ENTRYPOINT ["/entrypoint.sh"]