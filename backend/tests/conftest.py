import os
import subprocess
import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")

DOSEN = "dosen1+clerk_test@example.com"
ADMIN = "admin+clerk_test@example.com"
DOSEN2 = "dosen2+clerk_test@example.com"


def _token(email):
    out = subprocess.run(["python3", "/app/backend/tests_token.py", email], capture_output=True, text=True, timeout=60)
    return out.stdout.strip().splitlines()[-1]


def _client(email):
    s = requests.Session()
    tok = _token(email)
    s.headers.update({"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
    r = s.get(f"{BASE_URL}/api/me", timeout=30)
    if r.status_code != 200:
        pytest.skip(f"auth failed for {email}: {r.status_code}")
    return s


@pytest.fixture(scope="session")
def dosen():
    return _client(DOSEN)


@pytest.fixture(scope="session")
def admin():
    return _client(ADMIN)


@pytest.fixture(scope="session")
def dosen2():
    return _client(DOSEN2)
