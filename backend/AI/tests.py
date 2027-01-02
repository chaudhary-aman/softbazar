from unittest.mock import patch

import requests
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase

from products.models import category, product


class ProductSummaryTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(email="summary@example.com", role="seller")
        group = category.objects.create(name="Books")
        self.item = product.objects.create(
            name="Notebook", slug="summary-notebook", description="A paper notebook",
            price="12.00", stock=5, category=group, seller=self.user,
        )
        self.client.force_authenticate(user=self.user)
        self.url = reverse("product-summary", kwargs={"product_id": self.item.pk})

    @patch("AI.services.requests.post")
    def test_summary_returns_provider_text(self, post):
        post.return_value.json.return_value = {"response": "A paper notebook."}
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["summary"], "A paper notebook.")
        self.assertEqual(response.data["product_id"], self.item.pk)

    @patch("AI.services.requests.post", side_effect=requests.Timeout)
    def test_provider_timeout_returns_unavailable(self, post):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 503)

    @patch("AI.services.requests.post")
    def test_invalid_provider_response_returns_unavailable(self, post):
        post.return_value.json.return_value = {"response": ""}
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 503)

    @patch("AI.services.requests.post")
    def test_missing_product_does_not_call_provider(self, post):
        response = self.client.get(reverse("product-summary", kwargs={"product_id": 99999999}))
        self.assertEqual(response.status_code, 404)
        post.assert_not_called()
