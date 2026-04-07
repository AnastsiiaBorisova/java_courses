import pytest
import requests


BASE_URL = "https://jsonplaceholder.typicode.com"
HTTPBIN_URL = "https://httpbin.org"


def pytest_configure(config):
    # Keep a single place to see which URLs are used.
    config.addinivalue_line("markers", "api: API tests")


@pytest.fixture()
def session():
    s = requests.Session()
    try:
        yield s
    finally:
        s.close()


@pytest.fixture()
def base_url():
    return BASE_URL


@pytest.fixture()
def httpbin_url():
    return HTTPBIN_URL

