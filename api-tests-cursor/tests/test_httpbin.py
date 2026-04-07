import pytest


@pytest.mark.api
def test_httpbin_get_returns_url(session, httpbin_url):
    r = session.get(f"{httpbin_url}/get", timeout=10)
    assert r.status_code == 200

    body = r.json()
    assert body["url"].endswith("/get")


@pytest.mark.api
def test_httpbin_anything_echoes_json(session, httpbin_url):
    payload = {"cursor": True, "topic": "api-testing"}
    r = session.post(f"{httpbin_url}/anything", json=payload, timeout=10)
    assert r.status_code == 200

    body = r.json()
    assert body["json"] == payload

