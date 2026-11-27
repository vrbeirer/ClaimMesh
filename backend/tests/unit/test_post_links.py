from unittest.mock import MagicMock, Mock

import pytest

from app import post_links


def test_linkedin_short_link_resolves_a_share_post(monkeypatch):
    canonical = "https://www.linkedin.com/posts/example_announcement-share-123-AbCd/"
    redirect = MagicMock(is_redirect=True, headers={"Location": f"{canonical}?utm_source=example"})
    redirect.__enter__.return_value = redirect
    post = Mock(status_code=200, text='<meta property="og:description" content="A factual post. | 1,899 comments on LinkedIn">')
    get = Mock(side_effect=[redirect, post])
    monkeypatch.setattr(post_links.requests, "get", get)

    assert post_links.resolve_post("https://lnkd.in/p/example?tracking=1") == {
        "source": "linkedin", "url": canonical, "text": "A factual post.",
    }
    assert [call.args[0] for call in get.call_args_list] == ["https://lnkd.in/p/example", canonical]
    assert all(not call.kwargs["allow_redirects"] for call in get.call_args_list)


@pytest.mark.parametrize("target", [
    "https://www.linkedin.com.example.org/posts/example-share-123",
    "https://www.linkedin.com/in/example",
    "https://www.linkedin.com:8443/posts/example-share-123",
])
def test_linkedin_short_link_never_fetches_unsupported_targets(monkeypatch, target):
    redirect = MagicMock(is_redirect=True, headers={"Location": target})
    redirect.__enter__.return_value = redirect
    get = Mock(return_value=redirect)
    monkeypatch.setattr(post_links.requests, "get", get)

    with pytest.raises(ValueError):
        post_links.resolve_post("https://lnkd.in/p/example")
    get.assert_called_once()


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
