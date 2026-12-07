from django.test import TestCase

from .models import Subscriber


class SubscribeViewTest(TestCase):
    url = "/newsletter/inscrever/"

    def test_valid_subscription_creates_pending_subscriber(self):
        response = self.client.post(
            self.url,
            {"email": "  Leitor@Exemplo.com ", "consent": "on", "next": "/blog/"},
        )

        self.assertRedirects(response, "/blog/", fetch_redirect_response=False)
        subscriber = Subscriber.objects.get()
        self.assertEqual(subscriber.email, "leitor@exemplo.com")
        self.assertEqual(subscriber.status, Subscriber.Status.PENDING)
        self.assertIsNotNone(subscriber.consent_at)

    def test_consent_is_required(self):
        response = self.client.post(self.url, {"email": "a@b.com"})

        self.assertEqual(response.status_code, 302)
        self.assertFalse(Subscriber.objects.exists())

    def test_duplicate_email_does_not_create_second_record(self):
        data = {"email": "a@b.com", "consent": "on"}

        self.client.post(self.url, data)
        self.client.post(self.url, data)

        self.assertEqual(Subscriber.objects.count(), 1)

    def test_external_next_url_is_ignored(self):
        response = self.client.post(
            self.url,
            {"email": "a@b.com", "consent": "on", "next": "https://malicioso.com/"},
        )

        self.assertRedirects(response, "/", fetch_redirect_response=False)

    def test_get_not_allowed(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_same_message_for_new_and_existing_email(self):
        data = {"email": "a@b.com", "consent": "on"}

        first = self.client.post(self.url, data, follow=True)
        second = self.client.post(self.url, data, follow=True)

        # A página de destino não exibe as mensagens, então elas se
        # acumulam: compara a última de cada envio.
        last_first = [str(m) for m in first.context["messages"]][-1]
        last_second = [str(m) for m in second.context["messages"]][-1]
        self.assertEqual(last_first, last_second)
