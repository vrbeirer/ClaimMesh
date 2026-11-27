import pytest
from fastapi import HTTPException

from app import work_budget


def test_work_budget_caps_concurrency_and_starts_per_minute(monkeypatch):
    now = [1.0]
    monkeypatch.setattr(work_budget, "monotonic", lambda: now[0])
    budget = work_budget.WorkBudget(concurrent=1, per_minute=2)

    with budget.slot():
        with pytest.raises(HTTPException) as busy:
            with budget.slot():
                pytest.fail("The active provider call already occupies the slot")
        assert busy.value.status_code == 429

    with budget.slot():
        pass
    with pytest.raises(HTTPException) as limited:
        with budget.slot():
            pytest.fail("The minute's budget is already spent")
    assert limited.value.status_code == 429
    assert limited.value.headers["Retry-After"] == "60"

    now[0] += 60
    with budget.slot():
        pass
