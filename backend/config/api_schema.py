from rest_framework import serializers


class MessageSerializer(serializers.Serializer):
    message = serializers.CharField()


class ProfileSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    email = serializers.EmailField(read_only=True)
    first_name = serializers.CharField(read_only=True, allow_blank=True)
    last_name = serializers.CharField(read_only=True, allow_blank=True)
    role = serializers.CharField(read_only=True)


class LoginResponseSerializer(serializers.Serializer):
    message = serializers.CharField()
    refresh = serializers.CharField()
    access = serializers.CharField()


class SummaryResponseSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    product_name = serializers.CharField()
    summary = serializers.CharField()


class CheckoutResponseSerializer(serializers.Serializer):
    message = serializers.CharField()
    order_id = serializers.IntegerField()
    total_price = serializers.CharField()
    status = serializers.CharField()
    expires_at = serializers.DateTimeField()


class PaymentResponseSerializer(serializers.Serializer):
    payment_id = serializers.IntegerField()
    order_id = serializers.IntegerField()
    amount = serializers.CharField()
    payment_status = serializers.CharField()
    form_url = serializers.URLField()
    payment_fields = serializers.DictField(child=serializers.CharField())


class PaymentCallbackSerializer(serializers.Serializer):
    message = serializers.CharField()
    payment_id = serializers.IntegerField(required=False)
    order_id = serializers.IntegerField(required=False)
    payment_status = serializers.CharField()
    order_status = serializers.CharField(required=False)
