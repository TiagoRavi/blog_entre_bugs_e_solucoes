"""
Ajudantes de segurança: IP do visitante, log de login e filtro de alerta.

Importado em BlogConfig.ready() para conectar o sinal de login.
"""

import logging

from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

security_log = logging.getLogger("seguranca")


# ======================================================
# IP DO VISITANTE
# ======================================================
def client_ip(request):
    """
    IP real do visitante atrás do Nginx (usado pelo django-axes).

    O Nginx acrescenta o IP de quem conectou ao fim do X-Forwarded-For
    (proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for).
    Por isso vale o ÚLTIMO item: os anteriores vêm do próprio visitante
    e podem ser forjados. Sem o cabeçalho, usa o REMOTE_ADDR.
    """
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    parts = [p.strip() for p in forwarded.split(",") if p.strip()]

    if parts:
        return parts[-1]

    return request.META.get("REMOTE_ADDR")


# ======================================================
# LOG DE LOGIN
# ======================================================
@receiver(user_logged_in)
def log_login(sender, request, user, **kwargs):
    """
    Registra todo login com usuário e IP.

    As falhas já são registradas pelo django-axes. %r escapa quebras
    de linha, para ninguém forjar linhas no log pelo nome de usuário.
    """
    ip = client_ip(request) if request is not None else None
    security_log.info("login ok usuario=%r ip=%r", user.get_username(), ip)


# ======================================================
# FILTRO DE ALERTA
# ======================================================
class LockoutOnlyFilter(logging.Filter):
    """
    Deixa passar só os bloqueios do django-axes.

    O axes também registra cada senha errada como WARNING; mandar
    e-mail por isso encheria a caixa de entrada com robôs.
    """

    def filter(self, record):
        return "Locking out" in record.getMessage()
