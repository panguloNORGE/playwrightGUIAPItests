import os
import time
import urllib.request

import pytest

WEB_URL = os.environ.get("WEB_URL", "http://localhost:8000")
POLICY_URL = os.environ.get("POLICY_URL", "http://localhost:8001")
PAYMENTS_URL = os.environ.get("PAYMENTS_URL", "http://localhost:8002")


def _is_up(url):
    try:
        with urllib.request.urlopen(f"{url}/health", timeout=1) as resp:
            return resp.status == 200
    except OSError:
        return False


@pytest.fixture(scope="session", autouse=True)
def services_running():
    """Wait up to 30 seconds for all three services to answer /health."""
    deadline = time.time() + 30
    for url in (WEB_URL, POLICY_URL, PAYMENTS_URL):
        while not _is_up(url):
            if time.time() > deadline:
                pytest.exit(f"{url} is not running. Start the services with: docker compose up -d")
            time.sleep(0.5)


@pytest.fixture
def api(playwright):
    """Playwright's HTTP client, for API calls inside tests."""
    context = playwright.request.new_context()
    yield context
    context.dispose()


@pytest.fixture(autouse=True)
def clean_data(api):
    """Start every test with empty systems, so tests do not depend on each other."""
    api.post(f"{POLICY_URL}/reset")
    api.post(f"{PAYMENTS_URL}/reset")


@pytest.fixture
def urls():
    return {"web": WEB_URL, "policy": POLICY_URL, "payments": PAYMENTS_URL}
