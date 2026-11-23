from unittest.mock import Mock

import pytest

from app import post_links


def test_x_embed_extracts_post_text_and_drops_tracking(monkeypatch):
    response = Mock(status_code=200)
    response.json.return_value = {
        "html": '<blockquote><p>Venus is the second planet.<br>Check the source.</p>Author</blockquote>'
    }
    get = Mock(return_value=response)
    monkeypatch.setattr(post_links.requests, "get", get)
    result = post_links.resolve_post("https://twitter.com/example/status/123?s=20")
    assert result == {
        "source": "twitter",
        "url": "https://x.com/example/status/123",
        "text": "Venus is the second planet.\nCheck the source.",
    }
    assert get.call_args.kwargs["allow_redirects"] is False


def test_linkedin_truncated_preview_requests_pasted_text(monkeypatch):
    response = Mock(status_code=200, text='<meta property="og:description" content="Partial post…">')
    monkeypatch.setattr(post_links.requests, "get", Mock(return_value=response))
    with pytest.raises(LookupError):
        post_links.resolve_post("https://www.linkedin.com/feed/update/urn:li:activity:123/")


@pytest.mark.parametrize("url", [
    "https://www.linkedin.com.example.org/posts/test_activity-123",
    "https://x.com:9000/example/status/123",
    "https://user@x.com/example/status/123",
    "https://x.com/example",
    "http://www.linkedin.com/feed/update/urn:li:activity:123",
])
def test_unsupported_link_is_rejected_without_fetching(monkeypatch, url):
    get = Mock()
    monkeypatch.setattr(post_links.requests, "get", get)
    with pytest.raises(ValueError):
        post_links.resolve_post(url)
    get.assert_not_called()
