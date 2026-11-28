import asyncio
from threading import Event
from time import sleep
from unittest.mock import Mock

import pytest
from httpx import ASGITransport, AsyncClient
from fastapi.testclient import TestClient

from app import main
from app.graph.graph import build_graph
from app.main import create_app
from app.schemas.agents import Critique, Extraction, Research, Verdict


def test_request_body_cap_is_enforced_before_the_pipeline():
    pipeline = Mock()
    with TestClient(create_app(lambda: pipeline)) as client:
        response = client.post("/api/check", content=iter([b" " * main.MAX_REQUEST_BYTES, b" "]),
                               headers={"Content-Type": "application/json"})
    assert response.status_code == 413
    pipeline.stream.assert_not_called()


def test_streamed_check_preserves_the_normal_verdict_contract():
    pipeline = Mock()
    pipeline.stream.side_effect = lambda *args, **kwargs: (state for state in [{"final_output": []}])
    payload = {"text": "This post is an opinion.", "source": "linkedin"}

    with TestClient(create_app(lambda: pipeline)) as client:
        normal = client.post("/check", json=payload)
        streamed = client.post("/check?stream=true", json=payload)

    assert normal.status_code == streamed.status_code == 200
    assert streamed.content.startswith(b" ")
    assert streamed.json() == normal.json() == {"claims": []}


def test_streamed_check_reports_pipeline_failure_in_the_body():
    pipeline = Mock()
    pipeline.stream.side_effect = RuntimeError
    payload = {"text": "A post to check.", "source": "twitter"}

    with TestClient(create_app(lambda: pipeline)) as client:
        normal = client.post("/check", json=payload)
        streamed = client.post("/check?stream=true", json=payload)

    assert normal.status_code == 503
    assert streamed.status_code == 200
    assert "error" in streamed.json()


def test_check_rejects_bare_link_without_using_the_pipeline():
    pipeline = Mock()
    payload = {"text": "https://www.linkedin.com/in/example", "source": "linkedin"}

    with TestClient(create_app(lambda: pipeline)) as client:
        for route in ("/api/check", "/check?stream=true"):
            response = client.post(route, json=payload)
            assert response.status_code == 422
            assert "direct public post link" in response.json()["detail"]

    pipeline.stream.assert_not_called()


@pytest.mark.parametrize("route", ["/api/check", "/check?stream=true"])
def test_slow_check_returns_completed_claims_with_notice(monkeypatch, route):
    monkeypatch.setattr(main, "CHECK_TIMEOUT", .15)
    verified = {"claim": "A claim", "verdict": "verified", "confidence": .9,
                "sources": [], "retries_used": 0}

    def states(*args, **kwargs):
        yield {"claims": ["A claim", "A second claim"], "final_output": [verified]}
        sleep(.4)
        yield {}
        pytest.fail("A cancelled check should not advance to more nodes")

    pipeline = Mock()
    pipeline.stream.side_effect = states
    with TestClient(create_app(lambda: pipeline)) as client:
        response = client.post(route, json={"text": "Two claims.", "source": "linkedin"})
    assert response.status_code == 200
    assert response.json()["claims"] == [verified]
    assert response.json()["notice"].startswith("Checked 1 of 2 claims.")


@pytest.mark.parametrize("verdict", ["verified", "unverified"])
def test_completed_response_is_reused_and_expires(monkeypatch, verdict):
    now = [10]
    monkeypatch.setattr(main, "monotonic", lambda: now[0])
    claim = {"claim": "A claim", "verdict": verdict, "confidence": .9, "retries_used": 0,
             "sources": [{"title": "Reference", "url": "https://example.org/"}]}
    def states(*args, **kwargs):
        yield {"claims": [claim["claim"]], "final_output": [claim]}

    pipeline = Mock()
    pipeline.stream.side_effect = states
    payload = {"text": "A post to check.", "source": "linkedin"}
    with TestClient(create_app(lambda: pipeline)) as client:
        first = client.post("/check?stream=true", json=payload)
        second = client.post("/api/check", json=payload)
        assert first.status_code == second.status_code == 200
        assert first.json() == second.json() == {"claims": [claim]}
        assert pipeline.stream.call_count == 1
        now[0] += main.RESULT_TTL
        client.post("/check", json=payload)
        assert pipeline.stream.call_count == 2


@pytest.mark.asyncio
async def test_web_and_feed_join_the_same_check(monkeypatch):
    started, release = asyncio.Event(), asyncio.Event()
    calls = []

    async def worker(run_check, body, stop, progress, account):
        calls.append(body)
        started.set()
        await release.wait()
        return main.CheckResponse(claims=[])

    monkeypatch.setattr(main, "run_in_threadpool", worker)
    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        payload = {"text": "A post to check.", "source": "linkedin"}
        feed = {"text": "A post   to check.\r\n\r\n#Tech #News", "source": "linkedin",
                "url": "https://www.linkedin.com/feed/update/urn:li:activity:123/"}
        first = asyncio.create_task(client.post("/check?stream=true", json=feed))
        await started.wait()
        second = asyncio.create_task(client.post("/api/check", json=payload))
        await asyncio.sleep(0)
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        release.set()
        assert (await second).json() == {"claims": []}
    assert len(calls) == 1


def test_after_feed_timeout_web_resumes_only_unfinished_claims(monkeypatch):
    monkeypatch.setattr(main, "CHECK_TIMEOUT", 1)
    release = Event()
    post = "The first claim. The second claim."
    extraction = Mock(return_value=Extraction(claims=["First claim", "Second claim"]))
    searched = []

    def search(claim, retry, feedback, previous, scope, post):
        searched.append(claim)
        if searched == ["First claim", "Second claim"]:
            release.wait(4)
        return Research(evidence=[])

    def verify(claim, evidence, feedback):
        return Verdict(verdict="verified" if claim == "First claim" else "unverified",
                       confidence=.75, reasoning="Test verdict", sources=[])

    pipeline = build_graph(extraction, search, verify, lambda *_: Critique(approved=True, feedback=""))
    feed = {"text": post + "\n\n#News #Technology", "source": "linkedin",
            "url": "https://www.linkedin.com/feed/update/urn:li:activity:123/"}
    web = {"text": post, "source": "linkedin"}
    with TestClient(create_app(lambda: pipeline)) as client:
        try:
            first = client.post("/check?stream=true", json=feed).json()
            assert first["notice"].startswith("Checked 1 of 2 claims.")
        finally:
            release.set()
        resumed = client.post("/api/check", json=web).json()
        assert client.post("/check?stream=true", json=feed).json() == resumed
    assert [item["claim"] for item in resumed["claims"]] == ["First claim", "Second claim"]
    assert resumed["claims"][0] == first["claims"][0]
    assert extraction.call_count == 1
    assert searched == ["First claim", "Second claim", "Second claim"]
