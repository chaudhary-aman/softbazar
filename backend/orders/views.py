from django.shortcuts import render
from rest_framework.views import APIView,status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db import transaction
import uuid
from django.conf import settings
from cart.models import CartUser
from products.models import product
from .models import Order, OrderItem, Payment
from .serializer import (
    OrderSerializer,
    OrderItemSerializer,
    PaymentInitiationSerializer,
)
from django.shortcuts import get_object_or_404
from decimal import Decimal
import base64
import hashlib
import hmac
import json
from decimal import Decimal, InvalidOperation
from django.db import transaction
from rest_framework.response import Response

from .models import Payment
from .services.esewa import (
    verify_esewa_response_signature,
    verify_esewa_transaction,
    normalize_esewa_amount
)
import requests
from django.shortcuts import get_object_or_404

def build_esewa_payment_form(payment, success_url, failure_url):
    """Build the eSewa v2 payment fields and signature."""
    amount = format(payment.amount, '.2f')
    transaction_uuid = payment.pid
    product_code = getattr(settings, 'ESEWA_MERCHANT_CODE', 'EPAYTEST')

    signed_field_names = 'total_amount,transaction_uuid,product_code'
    signed_data = (
        f'total_amount={amount},'
        f'transaction_uuid={transaction_uuid},'
        f'product_code={product_code}'
    )

    secret_key = getattr(settings, 'ESEWA_SECRET_KEY', '')
    signature = base64.b64encode(
        hmac.new(
            secret_key.encode('utf-8'),
            signed_data.encode('utf-8'),
            hashlib.sha256
        ).digest()
    ).decode('utf-8')

    return {
        'amount': amount,
        'tax_amount': '0.00',
        'total_amount': amount,
        'transaction_uuid': transaction_uuid,
        'product_code': product_code,
        'product_service_charge': '0.00',
        'product_delivery_charge': '0.00',
        'success_url': success_url,
        'failure_url': failure_url,
        'signed_field_names': signed_field_names,
        'signature': signature,
    }


class CheckOutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        cart = get_object_or_404(CartUser, user=request.user)

        cart_items = cart.cart_items.select_related('product').all()

        if not cart_items.exists():
            return Response(
                {'error': 'Cart is empty.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():

            locked_products = list(
                product.objects.select_for_update()
                .filter(
                    id__in=[item.product_id for item in cart_items]
                )
                .order_by('id')
            )

            product_dict = {p.id: p for p in locked_products}

            # Check stock before creating the order
            for item in cart_items:
                locked_product = product_dict.get(item.product_id)

                if locked_product is None:
                    return Response(
                        {'error': 'A product in your cart is unavailable.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                if item.quantity > locked_product.stock:
                    return Response(
                        {
                            'error': f'Insufficient stock for {locked_product.name}.'
                        },
                        status=status.HTTP_400_BAD_REQUEST
                    )

            # Calculate total price
            total_price = Decimal('0.00')

            for item in cart_items:
                locked_product = product_dict[item.product_id]
                total_price += locked_product.price * item.quantity

            # Create order
            order = Order.objects.create(
                user=request.user,
                total_price=total_price
            )

            # Create order items and reduce stock
            for item in cart_items:
                locked_product = product_dict[item.product_id]

                OrderItem.objects.create(
                    order=order,
                    product=locked_product,
                    quantity=item.quantity,
                    price=locked_product.price,
                    seller=locked_product.seller
                )

                locked_product.stock -= item.quantity
                locked_product.save(update_fields=['stock'])

            # Clear cart
            cart.cart_items.all().delete()

        # Return successful response
        return Response(
            {
                'message': 'Order created successfully.',
                'order_id': order.id,
                'total_price': str(order.total_price),
                'status': order.status
            },
            status=status.HTTP_201_CREATED
        )


class OrderListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        orders = Order.objects.filter(
            user=request.user
        ).order_by('-created_at')

        serializer = OrderSerializer(orders, many=True)

        return Response(serializer.data, status=status.HTTP_200_OK)



class PaymentInitiationView(APIView):
    permission_classes=[IsAuthenticated]
    def post(self,request):
        serializer=PaymentInitiationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order_id=serializer.validated_data['order_id']
        order=get_object_or_404(
            Order,
            id=order_id,
            user=request.user
        
        )
        if order.status=="paid":
            return Response({'error':'This order has already been paid'},
                            status=status.HTTP_400_BAD_REQUEST
                            )
        payment=Payment.objects.create(
            order=order,
            pid=str(uuid.uuid4()),
            amount=order.total_price,
            status='initiated'
        )

        payment_fields = build_esewa_payment_form(
            payment,
            success_url=request.build_absolute_uri('/api/orders/payment/success/'),
            failure_url=request.build_absolute_uri('/api/orders/payment/failure/')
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



class PaymentSuccessView(APIView):
    permission_classes = []

    def get(self, request):

        # 1. Receive Base64 response from eSewa
        encoded_data = request.query_params.get('data')

        if not encoded_data:
            return Response(
                {'error': 'Payment response data is missing.'},
                status=400
            )

        # 2. Decode Base64 into JSON
        try:
            decoded_bytes = base64.b64decode(
                encoded_data.replace(" ", "+"),
                validate=True
            )
            response_data = json.loads(decoded_bytes.decode('utf-8'))

            if not isinstance(response_data, dict):
                raise ValueError("Invalid response format")

        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            return Response(
                {'error': 'Invalid eSewa response data.'},
                status=400
            )

        # 3. Verify response signature
        if not verify_esewa_response_signature(response_data):
            return Response(
                {'error': 'Invalid payment response signature.'},
                status=400
            )

        # 4. Extract transaction information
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
                status=400
            )

        if product_code != settings.ESEWA_PRODUCT_CODE:
            return Response(
                {'error': 'Invalid eSewa product code.'},
                status=400
            )

        # 5. Find matching payment
        payment = get_object_or_404(
            Payment,
            pid=transaction_uuid
        )

        # 6. Validate payment amount
        try:
            received_amount = normalize_esewa_amount(callback_amount)
            expected_amount = normalize_esewa_amount(payment.amount)

        except ValueError:
            return Response(
                {'error': 'Invalid payment amount.'},
                status=400
            )

        if received_amount != expected_amount:
            return Response(
                {'error': 'Payment amount does not match.'},
                status=400
            )

        # 7. Check callback status
        if callback_status != 'COMPLETE':
            return Response(
                {
                    'message': 'eSewa has not confirmed a completed payment.',
                    'payment_status': callback_status
                },
                status=400
            )

        # 8. Verify transaction directly with eSewa
        try:
            esewa_result = verify_esewa_transaction(payment)

        except requests.RequestException:
            return Response(
                {'error': 'Unable to contact eSewa. Please retry verification.'},
                status=503
            )

        except ValueError:
            return Response(
                {'error': 'Invalid response from eSewa.'},
                status=502
            )

        # 9. Validate status API response
        if not isinstance(esewa_result, dict):
            return Response(
                {'error': 'Invalid response from eSewa.'},
                status=502
            )

        try:
            status_amount = normalize_esewa_amount(
                esewa_result.get('total_amount')
            )

        except ValueError:
            return Response(
                {'error': 'Invalid amount returned by eSewa.'},
                status=502
            )

        if (
            esewa_result.get('status') != 'COMPLETE'
            or esewa_result.get('transaction_uuid') != payment.pid
            or esewa_result.get('product_code') != settings.ESEWA_PRODUCT_CODE
            or status_amount != expected_amount
            or not esewa_result.get('ref_id')
        ):
            return Response(
                {
                    'error': 'eSewa transaction verification failed.',
                    'esewa_status': esewa_result.get('status')
                },
                status=400
            )

        # 10. Update payment and order atomically
        with transaction.atomic():

            payment = Payment.objects.select_for_update().get(
                id=payment.id
            )

            order = payment.order.__class__.objects.select_for_update().get(
                id=payment.order_id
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
                    status=400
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


class PaymentFailureView(APIView):
    permission_classes = []

    def get(self, request):

        return Response({
            'message': 'Payment was not completed.',
            'payment_status': 'not_completed'
        }, status=200)

               




