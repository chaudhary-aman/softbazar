import itertools
from locust import HttpUser, task, between

class AuthenticatedCustomer(HttpUser):
    wait_time = between(1, 3)

    customer_counter = itertools.count(1)

    def on_start(self):
        customer_number = next(self.customer_counter)

        self.access_token = None

        email = f"customer{customer_number}@softbazar.test"
        password = "Customer@12345"

        with self.client.post(
            "/api/accounts/logins/",
            json={
                "email": email,
                "password": password
            },
            name="Customer login",
            catch_response=True
        ) as response:

            if response.status_code != 200:
                response.failure(
                    f"Login failed: HTTP {response.status_code}"
                )
                return

            try:
                self.access_token = response.json()["access"]
                response.success()
            except (ValueError, KeyError):
                response.failure("Access token missing from response")

    @task
    def view_profile(self):
        if not self.access_token:
            return

        self.client.get(
            "/api/accounts/profiles/",
            headers={
                "Authorization": f"Bearer {self.access_token}"
            },
            name="Authenticated profile"
        )
