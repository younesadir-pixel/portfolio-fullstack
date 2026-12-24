import logging
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .serializers import MessageSerializer
from .models import Message, Visit
from django.core.mail import EmailMessage
from django.conf import settings

logger = logging.getLogger(__name__)


class TrackVisitView(APIView):
    """Handle lightweight, privacy-friendly visitor tracking"""
    throttle_scope = 'track_visit'

    def post(self, request, *args, **kwargs):
        try:
            path = str(request.data.get('path', '/'))[:255]
            referrer = str(request.data.get('referrer', ''))[:500] if request.data.get('referrer') else None
            user_agent = request.META.get('HTTP_USER_AGENT', '')[:500] if request.META.get('HTTP_USER_AGENT') else None

            visit = Visit.objects.create(
                path=path or '/',
                referrer=referrer,
                user_agent=user_agent
            )
            return Response({'success': True, 'visit_id': visit.id}, status=status.HTTP_201_CREATED)
        except Exception:
            logger.warning("Visitor tracking error", exc_info=True)
            return Response({'success': False, 'error': 'Unable to record visit.'}, status=status.HTTP_400_BAD_REQUEST)


class ContactMessageView(APIView):
    """Handle contact form submissions.
    Saves message to database first and sends Gmail SMTP notification with Reply-To.
    """
    throttle_scope = 'contact'

    def get_throttles(self):
        if self.request.method == 'GET':
            return []
        return super().get_throttles()

    def get(self, request, *args, **kwargs):
        return Response({
            'status': 'active',
            'endpoint': '/api/contact/',
            'method': 'POST',
            'required_fields': ['name', 'email', 'subject', 'message'],
            'description': 'Submit contact messages via POST. Messages are stored in the database and email notifications are sent.'
        }, status=status.HTTP_200_OK)

    def post(self, request, *args, **kwargs):
        # Honeypot spam check: bots often fill hidden fields like 'website'
        if isinstance(request.data, dict) and str(request.data.get('website', '')).strip():
            logger.info("Honeypot triggered on contact endpoint; dropping spam submission.")
            return Response({
                'success': True,
                'message': 'Your message has been sent successfully.',
                'email_notification': 'sent',
            }, status=status.HTTP_200_OK)

        serializer = MessageSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        message = serializer.save()

        smtp_user = getattr(settings, 'EMAIL_HOST_USER', None)
        smtp_password = getattr(settings, 'EMAIL_HOST_PASSWORD', None)
        recipient = getattr(settings, 'NOTIFICATION_EMAIL', None) or smtp_user or 'younesadir@gmail.com'

        if not smtp_user or not smtp_password:
            logger.error("Email delivery skipped: GMAIL_USER or GMAIL_PASSWORD is not configured.")
            return Response({
                'success': False,
                'saved_to_db': True,
                'email_notification': 'not_configured',
                'error': 'Your message was saved, but email delivery is not configured on the server. Please email me directly at younesadir@gmail.com.',
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        email_subject = f"[Portfolio Contact] {message.subject} — from {message.name}"
        email_body = (
            f"New contact message from your portfolio:\n\n"
            f"Name: {message.name}\n"
            f"Email: {message.email}\n"
            f"Subject: {message.subject}\n"
            f"Received: {message.created_at.strftime('%Y-%m-%d %H:%M:%S UTC')}\n\n"
            f"Message:\n{message.body}\n"
        )

        try:
            email_msg = EmailMessage(
                subject=email_subject,
                body=email_body,
                from_email=settings.DEFAULT_FROM_EMAIL or smtp_user,
                to=[recipient],
                reply_to=[message.email],
            )
            email_msg.send(fail_silently=False)
            logger.info("Contact email delivered for message id=%s", message.id)
            return Response({
                'success': True,
                'message': 'Your message has been sent successfully.',
                'email_notification': 'sent',
            }, status=status.HTTP_201_CREATED)
        except Exception:
            logger.exception("Email delivery failed for message id=%s", message.id)
            return Response({
                'success': False,
                'saved_to_db': True,
                'email_notification': 'failed',
                'error': 'Your message was saved, but email delivery failed right now. Please try again or email me directly at younesadir@gmail.com.',
            }, status=status.HTTP_502_BAD_GATEWAY)

