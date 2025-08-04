from locust import HttpUser, task, between
import random
import string
import os

def random_username(length=8):
    return ''.join(random.choices(string.ascii_lowercase + string.digits, k=length))

class MicroserviceUser(HttpUser):
    """
    Simulates load on auth-service microservice.
    """
    wait_time = between(0.5, 2)  # Simulate user "think time"

    # Allow override from command line OR env variable
    host = os.getenv("LOCUST_HOST", "http://localhost:5000")

    def on_start(self):
        """
        Runs when user spawns.
        Create user details once per user.
        """
        self.username = random_username()
        self.password = "testpass"

    @task(1)
    def signup(self):
        """
        Simulate user signup (less frequent).
        """
        try:
            response = self.client.post("/signup", json={
                "username": self.username,
                "password": self.password
            })
            if response.status_code in (201, 409):  # 409 = already exists
                response.success()
            else:
                response.failure(f"Signup unexpected status: {response.status_code}")
        except Exception as e:
            print(f"Signup error: {e}")

    @task(4)
    def login(self):
        """
        Simulate user login (most frequent).
        """
        try:
            response = self.client.post("/login", json={
                "username": self.username,
                "password": self.password
            })
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Login failed: {response.status_code}")
        except Exception as e:
            print(f"Login error: {e}")

    @task(1)
    def health_check(self):
        """
        Optional health check (very low weight).
        """
        self.client.get("/health")
