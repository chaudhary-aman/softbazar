
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
import base64
from django.core.files.uploadedfile import SimpleUploadedFile
from .models import ProductImage
from .models import category, product
from io import BytesIO
from PIL import Image


User = get_user_model()


class ProductTests(APITestCase):


    # 13. Anyone can list categories
    def test_category_list(self):
        response = self.client.get(reverse('category-list'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    # 14. Customer can create a category
    def test_customer_can_create_category(self):
        self.client.force_authenticate(user=self.customer)

        response = self.client.post(
            reverse('category-list'),
            {"name": "Clothing"}
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(category.objects.filter(name="Clothing").exists())

    # 15. Authenticated user can update a category
    def test_user_can_update_category(self):
        self.client.force_authenticate(user=self.customer)

        url = reverse(
            'category-detail',
            kwargs={'pk': self.category.id}
        )

        response = self.client.patch(url, {"name": "Computers"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.category.refresh_from_db()
        self.assertEqual(self.category.name, "Computers")

    # 16. Authenticated user can delete a category
    def test_user_can_delete_category(self):
        self.client.force_authenticate(user=self.customer)

        # Create a separate category because the existing one
        # is protected by the product foreign key.
        test_category = category.objects.create(name="Temporary")

        url = reverse(
            'category-detail',
            kwargs={'pk': test_category.id}
        )

        response = self.client.delete(url)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(
            category.objects.filter(id=test_category.id).exists()
        )

    # Helper method to generate a small valid PNG image
    def get_test_image(self):
        image = Image.new("RGB", (10, 10), color="red")

        buffer = BytesIO()
        image.save(buffer, format="PNG")
        buffer.seek(0)

        return SimpleUploadedFile(
            "test.png",
            buffer.getvalue(),
            content_type="image/png"
        )

    # 17. Seller can upload an image to their product
    
    def test_seller_can_upload_product_image(self):
        self.client.force_authenticate(user=self.seller)

        response = self.client.post(
            reverse('product-image-upload'),
            {
                "product": self.product.id,
                "image": self.get_test_image()
            },
            format='multipart'
        )

        print("UPLOAD RESPONSE:", response.data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        self.assertTrue(
            ProductImage.objects.filter(product=self.product).exists()
        )

    def test_seller_cannot_upload_image_to_other_seller_product(self):
        self.client.force_authenticate(user=self.other_seller)

        response = self.client.post(
            reverse('product-image-upload'),
            {
                "product": self.product.id,
                "image": self.get_test_image()
            },
            format='multipart'
        )

        print("UPLOAD RESPONSE:", response.data)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        self.assertFalse(
            ProductImage.objects.filter(product=self.product).exists()
        )

    # 19. Seller can delete their product image
    def test_seller_can_delete_product_image(self):
        image = ProductImage.objects.create(
            product=self.product,
            image=self.get_test_image()
        )

        self.client.force_authenticate(user=self.seller)

        url = reverse(
            'product-image-delete',
            kwargs={'pk': image.id}
        )

        response = self.client.delete(url)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        self.assertFalse(
            ProductImage.objects.filter(id=image.id).exists()
        )

    # 20. Seller cannot delete another seller's product image
    def test_seller_cannot_delete_other_seller_image(self):
        image = ProductImage.objects.create(
            product=self.product,
            image=self.get_test_image()
        )

        self.client.force_authenticate(user=self.other_seller)

        url = reverse(
            'product-image-delete',
            kwargs={'pk': image.id}
        )

        response = self.client.delete(url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

        self.assertTrue(
            ProductImage.objects.filter(id=image.id).exists()
        )


    def setUp(self):
        # Create two sellers and one customer
        self.seller = User.objects.create_user(
            email="seller@example.com",
            password="StrongPass123!",
            role="seller"
        )

        self.other_seller = User.objects.create_user(
            email="seller2@example.com",
            password="StrongPass123!",
            role="seller"
        )

        self.customer = User.objects.create_user(
            email="customer@example.com",
            password="StrongPass123!",
            role="customer"
        )

        # Create a category
        self.category = category.objects.create(
            name="Electronics",
            slug="electronics"
        )

        # Create a product
        self.product = product.objects.create(
            name="Laptop",
            slug="laptop",
            description="Gaming laptop",
            price=100000,
            stock=10,
            category=self.category,
            seller=self.seller
        )

        self.product_url = reverse(
            'product-list'
        )

        self.detail_url = reverse(
            'product-detail',
            kwargs={'pk': self.product.id}
        )

    # 1. Anyone can view products
    def test_product_list(self):
        response = self.client.get(self.product_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    # 2. Anyone can view an individual product
    def test_product_detail(self):
        response = self.client.get(self.detail_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['name'], "Laptop")

    # 3. Seller can create a product
    def test_seller_can_create_product(self):
        self.client.force_authenticate(user=self.seller)

        data = {
            "name": "Smartphone",
            "slug": "smartphone",
            "description": "Android smartphone",
            "price": "30000.00",
            "stock": 20,
            "category": self.category.id
        }

        response = self.client.post(self.product_url, data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        self.assertTrue(
            product.objects.filter(slug="smartphone").exists()
        )

        created_product = product.objects.get(slug="smartphone")

        self.assertEqual(created_product.seller, self.seller)

    # 4. Customer cannot create a product
    def test_customer_cannot_create_product(self):
        self.client.force_authenticate(user=self.customer)

        data = {
            "name": "Smartphone",
            "slug": "smartphone",
            "description": "Android smartphone",
            "price": "30000.00",
            "stock": 20,
            "category": self.category.id
        }

        response = self.client.post(self.product_url, data)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # 5. Seller can update their own product
    def test_seller_can_update_own_product(self):
        self.client.force_authenticate(user=self.seller)

        data = {
            "name": "Updated Laptop",
            "slug": "laptop",
            "description": "Updated gaming laptop",
            "price": "120000.00",
            "stock": 15,
            "category": self.category.id
        }

        response = self.client.put(self.detail_url, data)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.product.refresh_from_db()

        self.assertEqual(self.product.name, "Updated Laptop")

    # 6. Seller cannot update another seller's product
    def test_seller_cannot_update_other_seller_product(self):
        self.client.force_authenticate(user=self.other_seller)

        data = {
            "name": "Updated Laptop",
            "slug": "laptop",
            "description": "Updated gaming laptop",
            "price": "120000.00",
            "stock": 15,
            "category": self.category.id
        }

        response = self.client.put(self.detail_url, data)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # 7. Customer cannot update a product
    def test_customer_cannot_update_product(self):
        self.client.force_authenticate(user=self.customer)

        response = self.client.patch(
            self.detail_url,
            {"name": "Changed Laptop"}
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # 8. Seller can delete their own product
    def test_seller_can_delete_own_product(self):
        self.client.force_authenticate(user=self.seller)

        response = self.client.delete(self.detail_url)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        self.assertFalse(
            product.objects.filter(id=self.product.id).exists()
        )

    # 9. Customer cannot delete a product
    def test_customer_cannot_delete_product(self):
        self.client.force_authenticate(user=self.customer)

        response = self.client.delete(self.detail_url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # 10. Search products by name
    def test_search_products(self):
        response = self.client.get(
            self.product_url,
            {"search": "Laptop"}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)

    # 11. Filter products by category
    def test_filter_products_by_category(self):
        response = self.client.get(
            self.product_url,
            {"category": self.category.id}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)

    # 12. Sort products by price
    def test_sort_products_by_price(self):
        product.objects.create(
            name="Mouse",
            slug="mouse",
            price=1000,
            stock=20,
            category=self.category,
            seller=self.seller
        )

        response = self.client.get(
            self.product_url,
            {"sort": "price_low"}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        results = response.data['results']

        self.assertEqual(results[0]['name'], "Mouse")
        self.assertEqual(results[1]['name'], "Laptop")
