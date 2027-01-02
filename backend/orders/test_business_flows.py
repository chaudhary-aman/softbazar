from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import IntegrityError, close_old_connections, connections
from django.test import TransactionTestCase, override_settings, skipUnlessDBFeature
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase

from cart.models import CartItem, CartUser
from orders.models import Order, OrderItem, Payment
from orders.views import expire_order
from products.models import category, product


TEST_CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}


def make_catalog():
    users = get_user_model().objects
    seller = users.create_user(email="flow-seller@example.com", role="seller")
    buyer = users.create_user(email="flow-buyer@example.com", role="customer")
    group = category.objects.create(name="Flow electronics", slug="flow-electronics")
    item = product.objects.create(name="Flow laptop", slug="flow-laptop", category=group,
                                  seller=seller, price=Decimal("125.50"), stock=5)
    return buyer, group, item


@override_settings(CACHES=TEST_CACHES, SECURE_SSL_REDIRECT=False)
class BusinessFlowTests(APITestCase):
    def setUp(self):
        self.buyer, self.group, self.item = make_catalog()
        self.client.force_authenticate(user=self.buyer)

    def add_cart_item(self, quantity):
        cart = CartUser.objects.create(user=self.buyer)
        CartItem.objects.create(cart=cart, product=self.item, quantity=quantity)
        return cart

    def test_catalog_search_filter_and_detail(self):
        response = self.client.get(reverse("product-list"), {
            "search": "Flow laptop", "category": self.group.pk, "sort": "price_low"
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], self.item.pk)
        detail = self.client.get(reverse("product-detail", kwargs={"pk": self.item.pk}))
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["name"], self.item.name)

    def test_empty_search_and_missing_detail(self):
        response = self.client.get(reverse("product-list"), {"search": "no-matching-flow-item"})
        self.assertEqual(response.data["count"], 0)
        self.assertEqual(self.client.get(reverse("product-detail", kwargs={"pk": 99999999})).status_code, 404)

    def test_cart_total_and_quantity_update(self):
        cart = self.add_cart_item(2)
        item = cart.cart_items.get()
        response = self.client.patch(reverse("update_cart_item", kwargs={"item_id": item.pk}),
                                     {"quantity": 3}, format="json")
        self.assertEqual(response.status_code, 200)
        item.refresh_from_db()
        self.assertEqual(item.quantity, 3)
        response = self.client.get(reverse("cart"))
        self.assertEqual(Decimal(str(response.json()["cart_total"])), Decimal("376.50"))

    def test_add_update_and_remove_cart_item(self):
        url = reverse("add_to_cart")
        for quantity in (1, 2):
            response = self.client.post(url, {"product_id": self.item.pk, "quantity": quantity}, format="json")
            self.assertEqual(response.status_code, 200)
        item = CartItem.objects.get(cart__user=self.buyer, product=self.item)
        self.assertEqual(item.quantity, 3)
        response = self.client.patch(reverse("update_cart_item", kwargs={"item_id": item.pk}),
                                     {"quantity": 6}, format="json")
        self.assertEqual(response.status_code, 400)
        item.refresh_from_db()
        self.assertEqual(item.quantity, 3)
        response = self.client.delete(reverse("delete_cart_item", kwargs={"item_id": item.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(CartItem.objects.filter(pk=item.pk).exists())

    def test_checkout_database_failure_rolls_back_reservation(self):
        cart = self.add_cart_item(2)
        second = product.objects.create(name="Flow mouse", slug="flow-mouse", category=self.group,
                                        seller=self.item.seller, price=Decimal("10.00"), stock=5)
        CartItem.objects.create(cart=cart, product=second, quantity=1)
        original_create = OrderItem.objects.create
        calls = []

        def create_item(**kwargs):
            calls.append(1)
            if len(calls) == 2:
                raise IntegrityError("simulated database failure")
            return original_create(**kwargs)

        with patch("orders.views.OrderItem.objects.create", side_effect=create_item):
            with self.assertRaises(IntegrityError):
                self.client.post(reverse("checkout"), {}, format="json")
        self.item.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual((self.item.stock, second.stock), (5, 5))
        self.assertFalse(Order.objects.exists())
        self.assertFalse(OrderItem.objects.exists())
        self.assertEqual(cart.cart_items.count(), 2)

    def test_checkout_reserves_stock_and_clears_cart(self):
        cart = self.add_cart_item(2)
        response = self.client.post(reverse("checkout"), {}, format="json")
        self.assertEqual(response.status_code, 201)
        order = Order.objects.get(pk=response.data["order_id"])
        self.item.refresh_from_db()
        self.assertEqual(order.total_price, Decimal("251.00"))
        self.assertEqual(order.status, "pending_payment")
        self.assertEqual(order.items.get().quantity, 2)
        self.assertEqual(self.item.stock, 3)
        self.assertFalse(cart.cart_items.exists())

    def test_empty_cart_and_insufficient_stock_leave_stock_unchanged(self):
        cart = CartUser.objects.create(user=self.buyer)
        self.assertEqual(self.client.post(reverse("checkout"), {}, format="json").status_code, 400)
        CartItem.objects.create(cart=cart, product=self.item, quantity=6)
        self.assertEqual(self.client.post(reverse("checkout"), {}, format="json").status_code, 400)
        self.item.refresh_from_db()
        self.assertEqual(self.item.stock, 5)
        self.assertFalse(Order.objects.exists())
        self.assertTrue(cart.cart_items.exists())

    def test_expiry_restores_stock_only_once(self):
        self.add_cart_item(2)
        response = self.client.post(reverse("checkout"), {}, format="json")
        order = Order.objects.get(pk=response.data["order_id"])
        payment = Payment.objects.create(order=order, amount=order.total_price)
        order.expires_at = timezone.now() - timedelta(minutes=1)
        order.save(update_fields=["expires_at"])
        self.assertTrue(expire_order(order.pk))
        self.assertFalse(expire_order(order.pk))
        order.refresh_from_db()
        payment.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual((order.status, payment.status, self.item.stock), ("cancelled", "expired", 5))

    @patch("orders.views.build_esewa_payment_form", return_value={"test": "value"})
    def test_payment_initiation_reuses_pending_payment(self, form):
        self.add_cart_item(1)
        checkout = self.client.post(reverse("checkout"), {}, format="json")
        order_id = checkout.data["order_id"]
        first = self.client.post(reverse("payment_initiate"), {"order_id": order_id}, format="json")
        second = self.client.post(reverse("payment_initiate"), {"order_id": order_id}, format="json")
        self.assertEqual((first.status_code, second.status_code), (201, 201))
        self.assertEqual(first.data["payment_id"], second.data["payment_id"])
        self.assertEqual(Payment.objects.filter(order_id=order_id).count(), 1)


@override_settings(CACHES=TEST_CACHES, SECURE_SSL_REDIRECT=False)
class ConcurrentBusinessFlowTests(TransactionTestCase):
    @skipUnlessDBFeature("has_select_for_update")
    def test_simultaneous_checkout_respects_available_stock(self):
        buyer, _, item = make_catalog()
        item.stock = 3
        item.save(update_fields=["stock"])
        second = get_user_model().objects.create_user(email="flow-second@example.com", role="customer")
        for user in (buyer, second):
            cart = CartUser.objects.create(user=user)
            CartItem.objects.create(cart=cart, product=item, quantity=2)
        barrier = Barrier(2, timeout=15)

        def checkout(user_id):
            close_old_connections()
            try:
                client = APIClient()
                client.force_authenticate(user=get_user_model().objects.get(pk=user_id))
                barrier.wait()
                return client.post(reverse("checkout"), {}, format="json").status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(checkout, [buyer.pk, second.pk]))
        self.assertEqual(sorted(results), [201, 400])
        item.refresh_from_db()
        self.assertEqual(item.stock, 1)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(OrderItem.objects.count(), 1)
        self.assertEqual(CartItem.objects.count(), 1)

    @skipUnlessDBFeature("has_select_for_update")
    @patch("orders.views.build_esewa_payment_form", return_value={"test": "value"})
    def test_simultaneous_payment_initiation_reuses_payment(self, form):
        buyer, _, item = make_catalog()
        order = Order.objects.create(user=buyer, total_price=item.price)
        barrier = Barrier(2, timeout=15)

        def initiate(_):
            close_old_connections()
            try:
                client = APIClient()
                client.force_authenticate(user=get_user_model().objects.get(pk=buyer.pk))
                barrier.wait()
                response = client.post(reverse("payment_initiate"), {"order_id": order.pk}, format="json")
                return response.status_code, response.data.get("payment_id")
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(initiate, range(2)))
        self.assertEqual([code for code, _ in results], [201, 201])
        self.assertEqual(results[0][1], results[1][1])
        self.assertEqual(Payment.objects.filter(order=order).count(), 1)

    @skipUnlessDBFeature("has_select_for_update")
    def test_simultaneous_completed_callbacks_update_one_order(self):
        from django.conf import settings
        from orders.tests import OrderTests

        buyer, _, item = make_catalog()
        order = Order.objects.create(user=buyer, total_price=item.price)
        payment = Payment.objects.create(order=order, amount=item.price, pid=str(uuid4()))
        callback = OrderTests.create_esewa_callback(self, payment)
        provider_result = {
            "status": "COMPLETE",
            "total_amount": str(payment.amount),
            "transaction_uuid": payment.pid,
            "product_code": settings.ESEWA_PRODUCT_CODE,
            "ref_id": "TEST-REFERENCE",
        }
        barrier = Barrier(2, timeout=15)

        def complete(_):
            close_old_connections()
            try:
                client = APIClient()
                barrier.wait()
                return client.get(reverse("payment_success"), callback).status_code
            finally:
                connections.close_all()

        with patch("orders.views.verify_esewa_transaction", return_value=provider_result):
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(complete, range(2)))
        self.assertEqual(results, [200, 200])
        order.refresh_from_db()
        payment.refresh_from_db()
        self.assertEqual((order.status, payment.status), ("paid", "completed"))
        self.assertEqual(Payment.objects.filter(order=order).count(), 1)
