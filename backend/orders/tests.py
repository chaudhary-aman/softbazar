
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase

from products.models import category, product
from cart.models import CartUser, CartItem
from .models import Order, OrderItem, Payment
import base64
import hashlib
import hmac
import json
from django.conf import settings
import requests
User = get_user_model()


@override_settings(
    ESEWA_FORM_URL="https://rc-epay.esewa.com.np/api/epay/main/v2/form",
    ESEWA_PRODUCT_CODE="EPAYTEST",
    ESEWA_SECRET_KEY="test-secret-key"
)
class OrderTests(APITestCase):

    def setUp(self):
        self.seller = User.objects.create_user(
            email="seller@example.com",
            password="StrongPass123!",
            role="seller"
        )

        self.customer = User.objects.create_user(
            email="customer@example.com",
            password="StrongPass123!",
            role="customer"
        )

        self.other_customer = User.objects.create_user(
            email="other@example.com",
            password="StrongPass123!",
            role="customer"
        )

        self.category = category.objects.create(
            name="Electronics"
        )

        self.product = product.objects.create(
            name="Laptop",
            slug="laptop",
            description="Test laptop",
            price=Decimal("100000.00"),
            stock=10,
            category=self.category,
            seller=self.seller
        )

        self.cart = CartUser.objects.create(user=self.customer)

        self.checkout_url = reverse("checkout")
        self.orders_url = reverse("my_orders")
        self.payment_url = reverse("payment_initiate")

    def add_cart_item(self, quantity=1):
        return CartItem.objects.create(
            cart=self.cart,
            product=self.product,
            quantity=quantity
        )

    def create_order(self, user=None, total=Decimal("100000.00")):
        return Order.objects.create(
            user=user or self.customer,
            total_price=total
        )

    def create_payment(self):
        order = self.create_order()

        payment = Payment.objects.create(
            order=order,
            pid="test-transaction-123",
            amount=order.total_price,
            status="initiated"
        )

        return order, payment

    def create_esewa_callback(self, payment, valid_signature=True, **overrides):
        response_data = {
            "status": "COMPLETE",
            "total_amount": format(payment.amount, ".2f"),
            "transaction_uuid": payment.pid,
            "product_code": settings.ESEWA_PRODUCT_CODE,
            "signed_field_names": (
                "status,total_amount,transaction_uuid,"
                "product_code,signed_field_names"
            )
        }

        response_data.update(overrides)

        fields = response_data["signed_field_names"].split(",")

        message = ",".join(
            f"{field}={response_data[field]}"
            for field in fields
        )

        signature = base64.b64encode(
            hmac.new(
                settings.ESEWA_SECRET_KEY.encode("utf-8"),
                message.encode("utf-8"),
                hashlib.sha256
            ).digest()
        ).decode("utf-8")

        if not valid_signature:
            signature = "invalid-signature"

        response_data["signature"] = signature

        encoded_data = base64.b64encode(
            json.dumps(response_data).encode("utf-8")
        ).decode("utf-8")

        return {"data": encoded_data}

    # ---------------- CHECKOUT TESTS ----------------

    def test_customer_can_checkout_successfully(self):
        self.client.force_authenticate(user=self.customer)
        self.add_cart_item(2)

        response = self.client.post(self.checkout_url)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(OrderItem.objects.count(), 1)

    def test_checkout_calculates_correct_total(self):
        self.client.force_authenticate(user=self.customer)
        self.add_cart_item(3)

        response = self.client.post(self.checkout_url)

        self.assertEqual(
            Decimal(response.data["total_price"]),
            Decimal("300000.00")
        )

    def test_checkout_deducts_product_stock(self):
        self.client.force_authenticate(user=self.customer)
        self.add_cart_item(3)

        self.client.post(self.checkout_url)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 7)

    def test_checkout_creates_order_item_correctly(self):
        self.client.force_authenticate(user=self.customer)
        self.add_cart_item(2)

        self.client.post(self.checkout_url)

        order_item = OrderItem.objects.get()

        self.assertEqual(order_item.product, self.product)
        self.assertEqual(order_item.quantity, 2)
        self.assertEqual(order_item.price, Decimal("100000.00"))
        self.assertEqual(order_item.seller, self.seller)

    def test_checkout_clears_cart(self):
        self.client.force_authenticate(user=self.customer)
        self.add_cart_item(2)

        self.client.post(self.checkout_url)

        self.assertEqual(self.cart.cart_items.count(), 0)

    def test_checkout_creates_pending_payment_order(self):
        self.client.force_authenticate(user=self.customer)
        self.add_cart_item(1)

        response = self.client.post(self.checkout_url)

        self.assertEqual(
            response.data["status"],
            "pending_payment"
        )

    def test_checkout_rejects_empty_cart(self):
        self.client.force_authenticate(user=self.customer)

        response = self.client.post(self.checkout_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(Order.objects.count(), 0)

    def test_checkout_rejects_insufficient_stock(self):
        self.client.force_authenticate(user=self.customer)
        self.product.stock = 1
        self.product.save()

        self.add_cart_item(2)

        response = self.client.post(self.checkout_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(OrderItem.objects.count(), 0)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 1)

        self.assertEqual(self.cart.cart_items.count(), 1)

    def test_unauthenticated_user_cannot_checkout(self):
        self.add_cart_item(1)

        response = self.client.post(self.checkout_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

        self.assertEqual(Order.objects.count(), 0)

    # ---------------- ORDER HISTORY TESTS ----------------

    def test_customer_can_view_own_orders(self):
        self.client.force_authenticate(user=self.customer)
        self.create_order()

        response = self.client.get(self.orders_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_customer_cannot_view_other_users_orders(self):
        self.client.force_authenticate(user=self.customer)
        self.create_order(user=self.other_customer)

        response = self.client.get(self.orders_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)

    def test_order_history_contains_order_items(self):
        self.client.force_authenticate(user=self.customer)

        order = self.create_order()

        OrderItem.objects.create(
            order=order,
            product=self.product,
            quantity=2,
            price=self.product.price,
            seller=self.seller
        )

        response = self.client.get(self.orders_url)

        self.assertEqual(len(response.data), 1)
        self.assertEqual(len(response.data[0]["items"]), 1)
        self.assertEqual(response.data[0]["items"][0]["quantity"], 2)

    def test_unauthenticated_user_cannot_view_orders(self):
        response = self.client.get(self.orders_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    # ---------------- PAYMENT INITIATION TESTS ----------------

    def test_customer_can_initiate_payment(self):
        self.client.force_authenticate(user=self.customer)
        order = self.create_order()

        response = self.client.post(
            self.payment_url,
            {"order_id": order.id},
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(response.data["payment_status"], "initiated")

    def test_payment_amount_matches_order_total(self):
        self.client.force_authenticate(user=self.customer)
        order = self.create_order(total=Decimal("250000.00"))

        response = self.client.post(
            self.payment_url,
            {"order_id": order.id},
            format="json"
        )

        self.assertEqual(
            response.data["amount"],
            "250000.00"
        )

    def test_payment_has_unique_transaction_reference(self):
        self.client.force_authenticate(user=self.customer)

        order1 = self.create_order()
        order2 = self.create_order()

        self.client.post(
            self.payment_url,
            {"order_id": order1.id},
            format="json"
        )

        self.client.post(
            self.payment_url,
            {"order_id": order2.id},
            format="json"
        )

        payments = Payment.objects.all()

        self.assertEqual(payments.count(), 2)
        self.assertNotEqual(payments[0].pid, payments[1].pid)

    def test_customer_cannot_initiate_payment_for_other_users_order(self):
        self.client.force_authenticate(user=self.customer)
        order = self.create_order(user=self.other_customer)

        response = self.client.post(
            self.payment_url,
            {"order_id": order.id},
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

        self.assertEqual(Payment.objects.count(), 0)

    def test_cannot_initiate_payment_for_already_paid_order(self):
        self.client.force_authenticate(user=self.customer)

        order = self.create_order()
        order.status = "paid"
        order.save()

        response = self.client.post(
            self.payment_url,
            {"order_id": order.id},
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(Payment.objects.count(), 0)

    def test_payment_rejects_invalid_order_id(self):
        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            self.payment_url,
            {"order_id": 99999},
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

    def test_unauthenticated_user_cannot_initiate_payment(self):
        order = self.create_order()

        response = self.client.post(
            self.payment_url,
            {"order_id": order.id},
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    # ---------------- PAYMENT CALLBACK TESTS ----------------

    def test_payment_success_rejects_missing_data(self):
        response = self.client.get(reverse("payment_success"))

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_payment_success_rejects_invalid_data(self):
        response = self.client.get(
            reverse("payment_success"),
            {"data": "invalid-base64"}
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_payment_failure_callback_returns_success_response(self):
        response = self.client.get(reverse("payment_failure"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["payment_status"],
            "not_completed"
        )

    
    def test_valid_esewa_callback_marks_payment_and_order_paid(self):
        order, payment = self.create_payment()
        callback = self.create_esewa_callback(payment)

        esewa_result = {
            "status": "COMPLETE",
            "total_amount": "100000.00",
            "transaction_uuid": payment.pid,
            "product_code": "EPAYTEST",
            "ref_id": "ESEWA-REF-123"
        }

        with patch(
            "orders.views.verify_esewa_transaction",
            return_value=esewa_result
        ) as mock_verify:
            response = self.client.get(
                reverse("payment_success"),
                callback
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["payment_status"], "completed")
        self.assertEqual(response.data["order_status"], "paid")

        payment.refresh_from_db()
        order.refresh_from_db()

        self.assertEqual(payment.status, "completed")
        self.assertEqual(payment.transaction_id, "ESEWA-REF-123")
        self.assertEqual(order.status, "paid")

        mock_verify.assert_called_once()

    def test_invalid_callback_signature_does_not_update_payment(self):
        order, payment = self.create_payment()

        callback = self.create_esewa_callback(
            payment,
            valid_signature=False
        )

        with patch("orders.views.verify_esewa_transaction") as mock_verify:
            response = self.client.get(
                reverse("payment_success"),
                callback
            )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data["error"],
            "Invalid payment response signature."
        )

        payment.refresh_from_db()
        order.refresh_from_db()

        self.assertEqual(payment.status, "initiated")
        self.assertEqual(order.status, "pending_payment")
        mock_verify.assert_not_called()

    def test_callback_rejects_wrong_product_code(self):
        order, payment = self.create_payment()

        callback = self.create_esewa_callback(
            payment,
            product_code="WRONG-CODE"
        )

        with patch("orders.views.verify_esewa_transaction") as mock_verify:
            response = self.client.get(
                reverse("payment_success"),
                callback
            )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data["error"],
            "Invalid eSewa product code."
        )

        payment.refresh_from_db()
        order.refresh_from_db()

        self.assertEqual(payment.status, "initiated")
        self.assertEqual(order.status, "pending_payment")
        mock_verify.assert_not_called()

    def test_callback_rejects_amount_mismatch(self):
        order, payment = self.create_payment()

        callback = self.create_esewa_callback(
            payment,
            total_amount="50000.00"
        )

        with patch("orders.views.verify_esewa_transaction") as mock_verify:
            response = self.client.get(
                reverse("payment_success"),
                callback
            )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data["error"],
            "Payment amount does not match."
        )

        payment.refresh_from_db()
        order.refresh_from_db()

        self.assertEqual(payment.status, "initiated")
        self.assertEqual(order.status, "pending_payment")
        mock_verify.assert_not_called()

    def test_callback_rejects_incomplete_payment(self):
        order, payment = self.create_payment()

        callback = self.create_esewa_callback(
            payment,
            status="PENDING"
        )

        with patch("orders.views.verify_esewa_transaction") as mock_verify:
            response = self.client.get(
                reverse("payment_success"),
                callback
            )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data["payment_status"],
            "PENDING"
        )

        payment.refresh_from_db()
        order.refresh_from_db()

        self.assertEqual(payment.status, "initiated")
        self.assertEqual(order.status, "pending_payment")
        mock_verify.assert_not_called()

    def test_esewa_status_api_failure_does_not_mark_order_paid(self):
        order, payment = self.create_payment()
        callback = self.create_esewa_callback(payment)

        with patch(
            "orders.views.verify_esewa_transaction",
            side_effect=requests.RequestException("Connection failed")
        ):
            response = self.client.get(
                reverse("payment_success"),
                callback
            )

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)

        payment.refresh_from_db()
        order.refresh_from_db()

        self.assertEqual(payment.status, "initiated")
        self.assertEqual(order.status, "pending_payment")

    def test_esewa_status_api_mismatch_does_not_mark_order_paid(self):
        order, payment = self.create_payment()
        callback = self.create_esewa_callback(payment)

        incorrect_result = {
            "status": "COMPLETE",
            "total_amount": "100000.00",
            "transaction_uuid": "different-transaction",
            "product_code": "EPAYTEST",
            "ref_id": "ESEWA-REF-123"
        }

        with patch(
            "orders.views.verify_esewa_transaction",
            return_value=incorrect_result
        ):
            response = self.client.get(
                reverse("payment_success"),
                callback
            )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data["error"],
            "eSewa transaction verification failed."
        )

        payment.refresh_from_db()
        order.refresh_from_db()

        self.assertEqual(payment.status, "initiated")
        self.assertEqual(order.status, "pending_payment")

    def test_duplicate_success_callback_does_not_duplicate_payment(self):
        order, payment = self.create_payment()
        callback = self.create_esewa_callback(payment)

        esewa_result = {
            "status": "COMPLETE",
            "total_amount": "100000.00",
            "transaction_uuid": payment.pid,
            "product_code": "EPAYTEST",
            "ref_id": "ESEWA-REF-123"
        }

        with patch(
            "orders.views.verify_esewa_transaction",
            return_value=esewa_result
        ):
            first_response = self.client.get(
                reverse("payment_success"),
                callback
            )

            second_response = self.client.get(
                reverse("payment_success"),
                callback
            )

        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertEqual(second_response.status_code, status.HTTP_200_OK)

        self.assertEqual(
            second_response.data["message"],
            "Payment was already verified."
        )

        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(Order.objects.count(), 1)

        payment.refresh_from_db()
        order.refresh_from_db()

        self.assertEqual(payment.status, "completed")
        self.assertEqual(payment.transaction_id, "ESEWA-REF-123")
        self.assertEqual(order.status, "paid")

