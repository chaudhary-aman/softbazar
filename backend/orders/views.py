from drf_spectacular.utils import extend_schema, extend_schema_view
from config.api_schema import CheckoutResponseSerializer, PaymentResponseSerializer, PaymentCallbackSerializer

import base64
import binascii
import json
import uuid
from datetime import timedelta
from decimal import Decimal

import requests

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from cart.models import CartUser
from products.models import product

from .models import Order, OrderItem, Payment
from .serializer import (
    OrderSerializer,
    PaymentInitiationSerializer,
)
from .services.esewa import (
    build_esewa_payment_form,
    verify_esewa_response_signature,
    verify_esewa_transaction,
    normalize_esewa_amount,
)


RESERVATION_MINUTES = 15


def expire_order(order_id):
    """Expire an unpaid order and restore its reserved stock."""

    with transaction.atomic():
        try:
            order = Order.objects.select_for_update().get(id=order_id)
        except Order.DoesNotExist:
            return False

        if (
            order.status != 'pending_payment'
            or order.expires_at > timezone.now()
        ):
            return False

        items = list(
            OrderItem.objects.filter(order=order).order_by('product_id')
        )

        product_ids = [item.product_id for item in items]

        locked_products = {
            p.id: p
            for p in product.objects.select_for_update()
            .filter(id__in=product_ids)
            .order_by('id')
        }

        for item in items:
            locked_product = locked_products.get(item.product_id)

            if locked_product:
                locked_product.stock += item.quantity
                locked_product.save(update_fields=['stock'])

        order.status = 'cancelled'
        order.save(update_fields=['status'])

        Payment.objects.filter(
            order=order,
            status__in=['initiated', 'pending']
        ).update(status='expired')

        return True


def expire_pending_orders():
    """Find and expire all orders whose reservation time has passed."""

    expired_ids = list(
        Order.objects.filter(
            status='pending_payment',
            expires_at__lte=timezone.now()
        ).values_list('id', flat=True)
    )

    for order_id in expired_ids:
        expire_order(order_id)


@extend_schema_view(post=extend_schema(request=None, responses={201: CheckoutResponseSerializer}))
class CheckOutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        expire_pending_orders()

        cart = get_object_or_404(CartUser, user=request.user)

        cart_items = list(
            cart.cart_items.select_related('product').all()
        )

        if not cart_items:
            return Response(
                {'error': 'Cart is empty.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():
            product_ids = sorted({
                item.product_id for item in cart_items
            })

            locked_products = {
                p.id: p
                for p in product.objects.select_for_update()
                .filter(id__in=product_ids)
                .order_by('id')
            }

            total_price = Decimal('0.00')

            for item in cart_items:
                locked_product = locked_products.get(item.product_id)

                if locked_product is None:
                    return Response(
                        {'error': 'A product in your cart is unavailable.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                if item.quantity > locked_product.stock:
                    return Response(
                        {
                            'error': (
                                f'Insufficient stock for '
                                f'{locked_product.name}.'
                            )
                        },
                        status=status.HTTP_400_BAD_REQUEST
                    )

                total_price += locked_product.price * item.quantity

            order = Order.objects.create(
                user=request.user,
                total_price=total_price,
                expires_at=(
                    timezone.now()
                    + timedelta(minutes=RESERVATION_MINUTES)
                )
            )

            for item in cart_items:
                locked_product = locked_products[item.product_id]

                OrderItem.objects.create(
                    order=order,
                    product=locked_product,
                    quantity=item.quantity,
                    price=locked_product.price,
                    seller=locked_product.seller
                )

                locked_product.stock -= item.quantity
                locked_product.save(update_fields=['stock'])

            cart.cart_items.all().delete()

        return Response(
            {
                'message': 'Order created. Stock reserved for 15 minutes.',
                'order_id': order.id,
                'total_price': str(order.total_price),
                'status': order.status,
                'expires_at': order.expires_at
            },
            status=status.HTTP_201_CREATED
        )


@extend_schema_view(get=extend_schema(responses=OrderSerializer(many=True)))
class OrderListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        orders = Order.objects.filter(
            user=request.user
        ).prefetch_related('items').order_by('-created_at')

        serializer = OrderSerializer(orders, many=True)

        return Response(serializer.data, status=status.HTTP_200_OK)


@extend_schema_view(post=extend_schema(request=PaymentInitiationSerializer, responses={201: PaymentResponseSerializer}))
class PaymentInitiationView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        expire_pending_orders()

        serializer = PaymentInitiationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        order_id = serializer.validated_data['order_id']

        with transaction.atomic():
            order = get_object_or_404(
                Order.objects.select_for_update(),
                id=order_id,
                user=request.user
            )

            if order.status == 'paid':
                return Response(
                    {'error': 'This order has already been paid.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if order.status != 'pending_payment':
                return Response(
                    {'error': 'This order is no longer payable.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if order.expires_at <= timezone.now():
                expired_order_id = order.id
                payment = None
            else:
                expired_order_id = None

                payment = (
                    Payment.objects.filter(
                        order=order,
                        status__in=['initiated', 'pending']
                    )
                    .order_by('-created_at')
                    .first()
                )

                if payment is None:
                    payment = Payment.objects.create(
                        order=order,
                        pid=str(uuid.uuid4()),
                        amount=order.total_price,
                        status='initiated'
                    )

        if expired_order_id is not None:
            expire_order(expired_order_id)

            return Response(
                {
                    'error': (
                        'The order reservation has expired. '
                        'Please checkout again.'
                    )
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        payment_fields = build_esewa_payment_form(
            payment,
            success_url=request.build_absolute_uri(
                '/api/orders/payment/success/'
            ),
            failure_url=request.build_absolute_uri(
                '/api/orders/payment/failure/'
            )
        )

        return Response(
            {
                'payment_id': payment.id,
                'order_id': order.id,
                'amount': str(payment.amount),
                'payment_status': payment.status,
                'form_url': settings.ESEWA_FORM_URL,
                'payment_fields': payment_fields
            },
            status=status.HTTP_201_CREATED
        )


@extend_schema_view(get=extend_schema(responses=PaymentCallbackSerializer))
class PaymentSuccessView(APIView):
    permission_classes = []

    def get(self, request):
        encoded_data = request.query_params.get('data')

        if not encoded_data:
            return Response(
                {'error': 'Payment response data is missing.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            decoded_bytes = base64.b64decode(
                encoded_data.replace(' ', '+'),
                validate=True
            )

            response_data = json.loads(
                decoded_bytes.decode('utf-8')
            )

            if not isinstance(response_data, dict):
                raise ValueError('Invalid response format')

        except (ValueError, UnicodeDecodeError, binascii.Error):
            return Response(
                {'error': 'Invalid eSewa response data.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not verify_esewa_response_signature(response_data):
            return Response(
                {'error': 'Invalid payment response signature.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        transaction_uuid = response_data.get('transaction_uuid')
        product_code = response_data.get('product_code')
        callback_status = response_data.get('status')
        callback_amount = response_data.get('total_amount')

        if not all([
            transaction_uuid,
            product_code,
            callback_amount
        ]):
            return Response(
                {'error': 'Required payment information is missing.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if product_code != settings.ESEWA_PRODUCT_CODE:
            return Response(
                {'error': 'Invalid eSewa product code.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        payment = get_object_or_404(
            Payment.objects.select_related('order'),
            pid=transaction_uuid
        )

        try:
            received_amount = normalize_esewa_amount(callback_amount)
            expected_amount = normalize_esewa_amount(payment.amount)
        except ValueError:
            return Response(
                {'error': 'Invalid payment amount.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if received_amount != expected_amount:
            return Response(
                {'error': 'Payment amount does not match.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if callback_status != 'COMPLETE':
            return Response(
                {
                    'message': 'eSewa has not confirmed a completed payment.',
                    'payment_status': callback_status
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            esewa_result = verify_esewa_transaction(payment)

        except requests.RequestException:
            return Response(
                {
                    'error': (
                        'Unable to contact eSewa. '
                        'Please retry verification.'
                    )
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )

        except (ValueError, TypeError):
            return Response(
                {'error': 'Invalid response from eSewa.'},
                status=status.HTTP_502_BAD_GATEWAY
            )

        if not isinstance(esewa_result, dict):
            return Response(
                {'error': 'Invalid response from eSewa.'},
                status=status.HTTP_502_BAD_GATEWAY
            )

        try:
            status_amount = normalize_esewa_amount(
                esewa_result.get('total_amount')
            )
        except ValueError:
            return Response(
                {'error': 'Invalid amount returned by eSewa.'},
                status=status.HTTP_502_BAD_GATEWAY
            )

        if (
            esewa_result.get('status') != 'COMPLETE'
            or esewa_result.get('transaction_uuid') != payment.pid
            or esewa_result.get('product_code') != settings.ESEWA_PRODUCT_CODE
            or status_amount != expected_amount
            or not esewa_result.get('ref_id')
        ):
            return Response(
                {'error': 'eSewa transaction verification failed.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Always acquire locks in this order:
        # Order -> Payment -> Product (where needed).
        with transaction.atomic():
            order = Order.objects.select_for_update().get(
                id=payment.order_id
            )

            payment = Payment.objects.select_for_update().get(
                id=payment.id
            )

            if payment.status == 'completed':
                return Response({
                    'message': 'Payment was already verified.',
                    'payment_status': payment.status,
                    'order_status': order.status
                })

            if order.status == 'paid':
                return Response(
                    {'error': 'This order has already been paid.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if order.status != 'pending_payment':
                return Response(
                    {
                        'error': (
                            'The order reservation has expired. '
                            'Contact support if eSewa charged you.'
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            if order.expires_at <= timezone.now():
                return Response(
                    {
                        'error': (
                            'The order reservation has expired. '
                            'Contact support if eSewa charged you.'
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            payment.status = 'completed'
            payment.transaction_id = esewa_result['ref_id']
            payment.save(
                update_fields=['status', 'transaction_id']
            )

            order.status = 'paid'
            order.save(update_fields=['status'])

        return Response({
            'message': 'Payment verified successfully.',
            'payment_id': payment.id,
            'order_id': order.id,
            'payment_status': payment.status,
            'order_status': order.status
        })


@extend_schema_view(get=extend_schema(responses=PaymentCallbackSerializer))
class PaymentFailureView(APIView):
    permission_classes = []

    def get(self, request):
        return Response(
            {
                'message': (
                    'Payment was not confirmed. Your stock reservation '
                    'will expire automatically after 15 minutes.'
                ),
                'payment_status': 'not_completed'
            },
            status=status.HTTP_200_OK
        )
