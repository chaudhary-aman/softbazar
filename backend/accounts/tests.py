
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()


class AccountTests(APITestCase):

    def setUp(self):
        # Create a user before each test
        self.user = User.objects.create_user(
            email="test@example.com",
            password="StrongPass123!"
        )

        self.register_url = reverse('registers')
        self.login_url = reverse('login')
        self.refresh_url = reverse('token_refresh')
        self.profile_url = reverse('profiles')

    # 1. Test successful registration
    def test_user_registration(self):
        data = {
            "email": "newuser@example.com",
            "password": "StrongPass123!"
        }

        response = self.client.post(self.register_url, data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            User.objects.filter(email="newuser@example.com").exists()
        )

    # 2. Test duplicate email registration
    def test_registration_with_existing_email(self):
        data = {
            "email": "test@example.com",
            "password": "StrongPass123!"
        }

        response = self.client.post(self.register_url, data)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    # 3. Test weak password
    def test_registration_with_weak_password(self):
        data = {
            "email": "weak@example.com",
            "password": "weak"
        }

        response = self.client.post(self.register_url, data)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    # 4. Test successful login
    def test_user_login(self):
        data = {
            "email": "test@example.com",
            "password": "StrongPass123!"
        }

        response = self.client.post(self.login_url, data)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    # 5. Test login with incorrect password
    def test_login_with_wrong_password(self):
        data = {
            "email": "test@example.com",
            "password": "WrongPassword123!"
        }

        response = self.client.post(self.login_url, data)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    # 6. Test profile access without authentication
    def test_profile_without_authentication(self):
        response = self.client.get(self.profile_url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    # 7. Test authenticated profile access
    def test_authenticated_user_can_view_profile(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.profile_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['email'], self.user.email)

    # 8. Test profile update
    def test_user_can_update_profile(self):
        self.client.force_authenticate(user=self.user)

        data = {
            "first_name": "Aman",
            "last_name": "Chaudhary"
        }

        response = self.client.patch(self.profile_url, data)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.user.refresh_from_db()

        self.assertEqual(self.user.first_name, "Aman")
        self.assertEqual(self.user.last_name, "Chaudhary")

    # 9. Test invalid profile update
    def test_profile_update_with_invalid_name(self):
        self.client.force_authenticate(user=self.user)

        data = {
            "first_name": "12345"
        }

        response = self.client.patch(self.profile_url, data)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    # 10. Test JWT refresh token
    def test_refresh_access_token(self):
        from rest_framework_simplejwt.tokens import RefreshToken

        refresh = RefreshToken.for_user(self.user)

        response = self.client.post(
            self.refresh_url,
            {"refresh": str(refresh)}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
