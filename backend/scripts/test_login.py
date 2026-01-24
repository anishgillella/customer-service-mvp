"""Test login endpoint."""

import httpx

response = httpx.post(
    "http://localhost:8000/api/v1/auth/login",
    json={"email": "admin@skyway.example.com", "password": "Admin123!"},
)
print(f"Status: {response.status_code}")
print(f"Response: {response.text}")
