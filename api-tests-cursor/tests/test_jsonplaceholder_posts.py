import pytest


@pytest.mark.api
def test_get_posts_returns_list(session, base_url):
    r = session.get(f"{base_url}/posts", timeout=10)
    assert r.status_code == 200

    data = r.json()
    assert isinstance(data, list)
    assert len(data) > 0


@pytest.mark.api
def test_get_single_post_has_expected_shape(session, base_url):
    post_id = 1
    r = session.get(f"{base_url}/posts/{post_id}", timeout=10)
    assert r.status_code == 200

    post = r.json()
    assert post["id"] == post_id
    assert isinstance(post["userId"], int)
    assert isinstance(post["title"], str)
    assert isinstance(post["body"], str)


@pytest.mark.api
def test_create_post_echoes_back_fields(session, base_url):
    payload = {"title": "hello", "body": "from cursor", "userId": 123}
    r = session.post(f"{base_url}/posts", json=payload, timeout=10)
    assert r.status_code in (200, 201)

    created = r.json()
    for k, v in payload.items():
        assert created.get(k) == v
    assert "id" in created

