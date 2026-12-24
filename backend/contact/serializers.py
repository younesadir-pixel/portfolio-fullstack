from rest_framework import serializers
from .models import Message


def _reject_header_injection(value, field_name):
    if '\r' in value or '\n' in value:
        raise serializers.ValidationError(f'{field_name} contains invalid line break characters.')
    return value


class MessageSerializer(serializers.ModelSerializer):
    """Serializer for contact messages with flexible payload handling (supports 'body' or 'message')"""

    message = serializers.CharField(source='body', required=False, allow_blank=True, max_length=5000)

    class Meta:
        model = Message
        fields = ['id', 'name', 'email', 'subject', 'body', 'message', 'created_at']
        read_only_fields = ['id', 'created_at']
        extra_kwargs = {
            'body': {'required': False, 'allow_blank': True, 'max_length': 5000},
            'subject': {'required': True, 'allow_blank': False, 'max_length': 150},
        }

    def to_internal_value(self, data):
        # Support both 'message' and 'body' in incoming JSON payload
        if isinstance(data, dict) and 'message' in data and 'body' not in data:
            data = data.copy()
            data['body'] = data['message']
        return super().to_internal_value(data)

    def validate_name(self, value):
        cleaned = (value or '').strip()
        if len(cleaned) < 2:
            raise serializers.ValidationError('Please enter your name (at least 2 characters).')
        return _reject_header_injection(cleaned, 'Name')

    def validate_email(self, value):
        cleaned = (value or '').strip()
        if not cleaned:
            raise serializers.ValidationError('Please enter a valid email address.')
        return _reject_header_injection(cleaned, 'Email')

    def validate_subject(self, value):
        cleaned = (value or '').strip()
        if len(cleaned) < 2:
            raise serializers.ValidationError('Please enter a subject (at least 2 characters).')
        return _reject_header_injection(cleaned, 'Subject')

    def validate(self, attrs):
        body = (attrs.get('body') or '').strip()
        if len(body) < 5:
            raise serializers.ValidationError({'message': 'Please enter a message (at least 5 characters).'})
        attrs['body'] = body
        return attrs
