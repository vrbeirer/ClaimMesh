from unittest.mock import Mock, call

import pytest
from ddgs.exceptions import DDGSException

from app.search import fallback


@pytest.mark.parametrize("recovers", [True, False])
def test_ddgs_tries_a_distinct_alternate(monkeypatch, recovers):
    provider = Mock()
    row = {"title": "Reference", "href": "https://example.org", "body": "Evidence"}
    provider.return_value.text.side_effect = [DDGSException(), [row] if recovers else DDGSException()]
    monkeypatch.setattr(fallback, "DDGS", provider)
    assert bool(fallback.search("query", "claim")) == recovers
    provider.assert_called_once_with(timeout=4)
    assert provider.return_value.text.call_args_list == [
        call("query", backend="auto", max_results=4),
        call("claim", backend="auto", max_results=4),
    ]


def test_ddgs_does_not_repeat_an_equivalent_query(monkeypatch):
    provider = Mock()
    provider.return_value.text.return_value = []
    monkeypatch.setattr(fallback, "DDGS", provider)
    assert fallback.search("Does this count?", "does this count.") == []
    provider.return_value.text.assert_called_once_with("Does this count?", backend="auto", max_results=4)
