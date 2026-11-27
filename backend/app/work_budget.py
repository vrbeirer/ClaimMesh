from collections import deque
from contextlib import contextmanager
from math import ceil
from threading import Lock
from time import monotonic

from fastapi import HTTPException


class WorkBudget:
    def __init__(self, concurrent: int, per_minute: int):
        self.concurrent = concurrent
        self.per_minute = per_minute
        self.active = 0
        self.starts = deque()
        self.lock = Lock()

    @contextmanager
    def slot(self):
        with self.lock:
            now = monotonic()
            while self.starts and self.starts[0] <= now - 60:
                self.starts.popleft()
            if self.active >= self.concurrent or len(self.starts) >= self.per_minute:
                retry_after = ceil(self.starts[0] + 60 - now) if len(self.starts) >= self.per_minute else 5
                raise HTTPException(
                    429, "ClaimMesh is busy. Try again shortly.", headers={"Retry-After": str(retry_after)}
                )
            self.active += 1
            self.starts.append(now)
        try:
            yield
        finally:
            with self.lock:
                self.active -= 1
