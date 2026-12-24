from unittest.mock import patch
from django.core.cache import cache
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase
from .models import Message, Visit


@override_settings(
    EMAIL_HOST_USER='younesadir@gmail.com',
    EMAIL_HOST_PASSWORD='test-app-password',
    NOTIFICATION_EMAIL='younesadir@gmail.com',
    DEFAULT_FROM_EMAIL='younesadir@gmail.com',
)
class ContactAPITests(APITestCase):
    def setUp(self):
        cache.clear()
    def test_contact_get_metadata(self):
        res = self.client.get('/api/contact/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['status'], 'active')

    @patch('contact.views.EmailMessage.send', return_value=1)
    def test_contact_post_success_sends_email_and_saves_db(self, mock_send):
        payload = {
            'name': 'Jane Doe',
            'email': 'jane@example.com',
            'subject': 'Job Opportunity',
            'message': 'Hello Younes, we would love to interview you.',
        }
        res = self.client.post('/api/contact/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(res.data['success'])
        self.assertEqual(res.data['email_notification'], 'sent')
        self.assertEqual(Message.objects.count(), 1)
        msg = Message.objects.first()
        self.assertEqual(msg.name, 'Jane Doe')
        self.assertEqual(msg.email, 'jane@example.com')
        mock_send.assert_called_once()

    @patch('contact.views.EmailMessage.send', side_effect=OSError('SMTP connection refused'))
    def test_contact_post_smtp_failure_returns_502_and_preserves_db(self, mock_send):
        payload = {
            'name': 'Jane Doe',
            'email': 'jane@example.com',
            'subject': 'Job Opportunity',
            'message': 'Hello Younes, testing SMTP failure handling.',
        }
        res = self.client.post('/api/contact/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertFalse(res.data['success'])
        self.assertTrue(res.data['saved_to_db'])
        self.assertEqual(res.data['email_notification'], 'failed')
        self.assertEqual(Message.objects.count(), 1)

    @patch('contact.views.EmailMessage.send')
    def test_contact_honeypot_drops_spam(self, mock_send):
        payload = {
            'name': 'Spam Bot',
            'email': 'bot@spam.example',
            'subject': 'Buy now',
            'message': 'Spam message content here.',
            'website': 'https://spam.example',
        }
        res = self.client.post('/api/contact/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(Message.objects.count(), 0)
        mock_send.assert_not_called()

    def test_contact_validation_rejects_invalid_and_header_injection(self):
        res = self.client.post('/api/contact/', {
            'name': 'A',
            'email': 'not-an-email',
            'subject': '',
            'message': 'hi',
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        res_inj = self.client.post('/api/contact/', {
            'name': 'Evil\r\nBcc: victim@example.com',
            'email': 'evil@example.com',
            'subject': 'Test',
            'message': 'Testing header injection protection.',
        }, format='json')
        self.assertEqual(res_inj.status_code, status.HTTP_400_BAD_REQUEST)

    def test_track_visit_creates_record(self):
        res = self.client.post('/api/track-visit/', {'path': '/projects'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(res.data['success'])
        self.assertEqual(Visit.objects.count(), 1)

    def test_cors_preflight_allows_vercel_origins(self):
        for origin in ('https://frontend-six-beryl-25.vercel.app', 'https://younes-sadir.vercel.app'):
            res = self.client.options(
                '/api/contact/',
                HTTP_ORIGIN=origin,
                HTTP_ACCESS_CONTROL_REQUEST_METHOD='POST',
                HTTP_ACCESS_CONTROL_REQUEST_HEADERS='content-type',
            )
            self.assertEqual(res.status_code, status.HTTP_200_OK)
            self.assertEqual(res.headers.get('Access-Control-Allow-Origin'), origin)
