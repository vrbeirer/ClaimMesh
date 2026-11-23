from unittest.mock import Mock, call

import pytest
from ddgs.exceptions import DDGSException

from app.search import fallback


@pytest.mark.parametrize("recovers", [True, False])
def test_ddgs_backoff(monkeypatch, recovers):
    provider, sleep = Mock(), Mock()
    row = {"title": "Reference", "href": "https://example.org", "body": "Evidence"}
    provider.return_value.text.side_effect = [DDGSException(), [], [row] if recovers else DDGSException()]
    monkeypatch.setattr(fallback, "DDGS", provider)
    monkeypatch.setattr(fallback, "sleep", sleep)
    assert bool(fallback.search("query", "claim")) == recovers
    assert sleep.call_args_list == [call(0.5), call(1.0)]
    assert provider.return_value.text.call_args_list == [
        call("query", backend="auto", max_results=4),
        call("claim", backend="auto", max_results=4),
        call("query", backend="duckduckgo", max_results=4),
    ]
