
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase

from products.models import category, product
from .models import CartUser, CartItem

User = get_user_model()


class CartTests(APITestCase):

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

        self.add_url = reverse("add_to_cart")
        self.view_url = reverse("cart")

    def add_product(self, quantity=1):
        return self.client.post(
            self.add_url,
            {
                "product_id": self.product.id,
                "quantity": quantity
            },
            format="json"
        )

    # 1. Authenticated user can add product

    def test_customer_can_add_product_to_cart(self):
        self.client.force_authenticate(user=self.customer)

        response = self.add_product(2)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertTrue(
            CartItem.objects.filter(
                cart__user=self.customer,
                product=self.product,
                quantity=2
            ).exists()
        )

    # 2. Unauthenticated user cannot add product

    def test_unauthenticated_user_cannot_add_product(self):
        response = self.add_product()

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    # 3. User can view cart

    def test_customer_can_view_cart(self):
        self.client.force_authenticate(user=self.customer)

        self.add_product(2)

        response = self.client.get(self.view_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.json()["cart_items"]), 1)

    # 4. Unauthenticated user cannot view cart

    def test_unauthenticated_user_cannot_view_cart(self):
        response = self.client.get(self.view_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    # 5. Adding same product increases quantity

    def test_adding_same_product_increases_quantity(self):
        self.client.force_authenticate(user=self.customer)

        self.add_product(2)
        self.add_product(3)

        cart_item = CartItem.objects.get(
            cart__user=self.customer,
            product=self.product
        )

        self.assertEqual(cart_item.quantity, 5)

        self.assertEqual(
            CartItem.objects.filter(cart__user=self.customer).count(),
            1
        )

    # 6. Cannot add more than available stock

    def test_customer_cannot_add_more_than_stock(self):
        self.client.force_authenticate(user=self.customer)

        response = self.add_product(11)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        self.assertFalse(
            CartItem.objects.filter(cart__user=self.customer).exists()
        )

    # 7. Cannot exceed stock when adding to existing quantity

    def test_adding_product_again_cannot_exceed_stock(self):
        self.client.force_authenticate(user=self.customer)

        self.add_product(8)
        response = self.add_product(3)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        cart_item = CartItem.objects.get(
            cart__user=self.customer,
            product=self.product
        )

        self.assertEqual(cart_item.quantity, 8)

    # 8. Quantity must be at least 1

    def test_customer_cannot_add_zero_quantity(self):
        self.client.force_authenticate(user=self.customer)

        response = self.add_product(0)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    # 9. Invalid product ID is rejected

    def test_customer_cannot_add_invalid_product(self):
        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            self.add_url,
            {
                "product_id": 99999,
                "quantity": 1
            },
            format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    # 10. Different users have separate carts

    def test_users_have_separate_carts(self):
        self.client.force_authenticate(user=self.customer)
        self.add_product(2)

        self.client.force_authenticate(user=self.other_customer)
        response = self.client.get(self.view_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.json()["cart_items"]), 0)

    # 11. Cart total is calculated correctly

    def test_cart_total_is_calculated_correctly(self):
        self.client.force_authenticate(user=self.customer)

        self.add_product(2)

        response = self.client.get(self.view_url)

        self.assertEqual(
            Decimal(response.json()["cart_total"]),
            Decimal("200000.00")
        )

    # 12. Customer can update cart item quantity

    def test_customer_can_update_cart_item_quantity(self):
        self.client.force_authenticate(user=self.customer)
        self.add_product(2)

        item = CartItem.objects.get(cart__user=self.customer)

        response = self.client.patch(
            reverse("update_cart_item", kwargs={"item_id": item.id}),
            {"quantity": 5},
            format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        item.refresh_from_db()
        self.assertEqual(item.quantity, 5)

    # 13. Customer cannot update another user's item

    def test_customer_cannot_update_other_users_cart_item(self):
        self.client.force_authenticate(user=self.customer)
        self.add_product(2)

        item = CartItem.objects.get(cart__user=self.customer)

        self.client.force_authenticate(user=self.other_customer)

        response = self.client.patch(
            reverse("update_cart_item", kwargs={"item_id": item.id}),
            {"quantity": 3},
            format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    # 14. Cannot update quantity beyond stock

    def test_customer_cannot_update_quantity_beyond_stock(self):
        self.client.force_authenticate(user=self.customer)
        self.add_product(2)

        item = CartItem.objects.get(cart__user=self.customer)

        response = self.client.patch(
            reverse("update_cart_item", kwargs={"item_id": item.id}),
            {"quantity": 11},
            format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    # 15. Customer can delete cart item

    def test_customer_can_delete_cart_item(self):
        self.client.force_authenticate(user=self.customer)
        self.add_product(2)

        item = CartItem.objects.get(cart__user=self.customer)

        response = self.client.delete(
            reverse("delete_cart_item", kwargs={"item_id": item.id})
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(CartItem.objects.filter(id=item.id).exists())

    # 16. Customer cannot delete another user's item

    def test_customer_cannot_delete_other_users_cart_item(self):
        self.client.force_authenticate(user=self.customer)
        self.add_product(2)

        item = CartItem.objects.get(cart__user=self.customer)

        self.client.force_authenticate(user=self.other_customer)

        response = self.client.delete(
            reverse("delete_cart_item", kwargs={"item_id": item.id})
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(CartItem.objects.filter(id=item.id).exists())

    # 17. Unauthenticated user cannot update cart item

    def test_unauthenticated_user_cannot_update_cart_item(self):
        self.client.force_authenticate(user=self.customer)
        self.add_product(2)

        item = CartItem.objects.get(cart__user=self.customer)

        self.client.force_authenticate(user=None)

        response = self.client.patch(
            reverse("update_cart_item", kwargs={"item_id": item.id}),
            {"quantity": 3},
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    # 18. Unauthenticated user cannot delete cart item

    def test_unauthenticated_user_cannot_delete_cart_item(self):
        self.client.force_authenticate(user=self.customer)
        self.add_product(2)

        item = CartItem.objects.get(cart__user=self.customer)

        self.client.force_authenticate(user=None)

        response = self.client.delete(
            reverse("delete_cart_item", kwargs={"item_id": item.id})
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )
