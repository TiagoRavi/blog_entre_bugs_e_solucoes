from django.contrib.auth import get_user_model
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings

from config.security import client_ip


# ======================================================
# IP DO VISITANTE (django-axes atrás do Nginx)
# ======================================================
class ClientIpTest(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def test_uses_last_forwarded_address(self):
        # O primeiro item pode ser forjado pelo visitante; o Nginx
        # acrescenta o IP real no fim.
        request = self.factory.get(
            "/", HTTP_X_FORWARDED_FOR="1.1.1.1, 203.0.113.7", REMOTE_ADDR="172.18.0.1"
        )
        self.assertEqual(client_ip(request), "203.0.113.7")

    def test_falls_back_to_remote_addr(self):
        request = self.factory.get("/", REMOTE_ADDR="198.51.100.2")
        self.assertEqual(client_ip(request), "198.51.100.2")


# ======================================================
# CABEÇALHOS DE SEGURANÇA
# ======================================================
class SecurityHeadersTest(TestCase):
    def test_csp_and_permissions_policy(self):
        response = self.client.get("/health/")

        csp = response.headers["Content-Security-Policy"]
        self.assertIn("object-src 'none'", csp)
        self.assertIn("base-uri 'self'", csp)
        self.assertIn("frame-ancestors 'none'", csp)
        self.assertIn("https://*.sibforms.com", csp)
        # Settings de teste têm DEBUG=False, como produção.
        self.assertIn("upgrade-insecure-requests", csp)

        self.assertIn("camera=()", response.headers["Permissions-Policy"])


# ======================================================
# LIMITE DE TENTATIVAS NO ADMIN (django-axes)
# ======================================================
@override_settings(AXES_ENABLED=True)
class AdminLockoutTest(TestCase):
    URL = "/admin/login/"

    def setUp(self):
        get_user_model().objects.create_superuser("dono", "dono@example.com", "senha-forte-123")

    def login(self, password, ip="203.0.113.7"):
        return self.client.post(
            self.URL,
            {"username": "dono", "password": password, "next": "/admin/"},
            REMOTE_ADDR=ip,
        )

    def test_blocks_after_five_failures(self):
        for _ in range(5):
            self.login("errada")

        # Mesmo com a senha certa, o IP fica bloqueado.
        response = self.login("senha-forte-123")
        self.assertEqual(response.status_code, 429)

    def test_attacker_ip_does_not_lock_owner(self):
        for _ in range(5):
            self.login("errada", ip="203.0.113.66")

        response = self.login("senha-forte-123", ip="198.51.100.10")
        self.assertEqual(response.status_code, 302)

    def test_success_resets_counter(self):
        for _ in range(4):
            self.login("errada")

        self.assertEqual(self.login("senha-forte-123").status_code, 302)


# ======================================================
# SANITIZAÇÃO DO HTML DOS POSTS (A05, XSS)
# ======================================================
class SanitizeHtmlTest(SimpleTestCase):
    def clean(self, html):
        from blog.utils.content import prepare_content

        return prepare_content(html)

    def test_removes_scripts_and_event_handlers(self):
        html = self.clean('<p onclick="roubar()">Oi<script>alert(1)</script></p>')
        self.assertNotIn("script", html)
        self.assertNotIn("onclick", html)
        self.assertIn("<p>Oi</p>", html)

    def test_removes_javascript_links(self):
        html = self.clean('<a href="javascript:alert(1)">clique</a>')
        self.assertNotIn("javascript:", html)

    def test_keeps_editor_formatting(self):
        html = self.clean(
            '<p style="text-align: center; position: fixed">Centro</p>'
            '<pre class="language-python"><code class="language-python">x = 1</code></pre>'
            '<table><tr><td colspan="2">a</td></tr></table>'
        )
        self.assertIn('style="text-align:center"', html)
        self.assertNotIn("position", html)
        self.assertIn('class="language-python"', html)
        self.assertIn('colspan="2"', html)

    def test_iframe_only_from_youtube(self):
        ok = self.clean('<iframe src="https://www.youtube.com/embed/abc123"></iframe>')
        bad = self.clean('<iframe src="https://site-malicioso.example/x"></iframe>')
        self.assertIn("youtube.com/embed/abc123", ok)
        self.assertNotIn("site-malicioso", bad)

    def test_h1_becomes_h2_not_removed(self):
        self.assertIn("<h2>Título</h2>", self.clean("<h1>Título</h1>"))

    @override_settings(AFFILIATE_LINK_PATTERNS=[r"amzn\.to"])
    def test_affiliate_rel_still_added(self):
        html = self.clean('<a href="https://amzn.to/xyz">livro</a>')
        self.assertIn("sponsored", html)
        self.assertIn('data-affiliate="content"', html)

    def test_faq_filter_sanitizes(self):
        from blog.templatetags.content_tags import safe_html

        html = safe_html("<b>ok</b><img src=x onerror=alert(1)>")
        self.assertIn("<b>ok</b>", html)
        self.assertNotIn("onerror", html)
