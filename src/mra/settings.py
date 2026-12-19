"""What changes between one computer and another. Read from the environment, so that the code stays the same everywhere."""

import os
import time
from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from threading import Lock

HOME = ("localhost", "127.0.0.1")


@dataclass(frozen=True)
class Settings:
    qdrant_url: str
    allowed_hosts: list[str]  # the names this server answers to
    questions_per_hour: int | None  # for one visitor. None: no limit
    questions_per_day: int | None  # for all visitors together

    @classmethod
    def read(cls, env: Mapping[str, str] = os.environ) -> "Settings":
        number = lambda name: int(env[name]) if env.get(name) else None
        names = [name.strip() for name in env.get("ALLOWED_HOSTS", "").split(",") if name.strip()]
        return cls(env.get("QDRANT_URL") or "http://localhost:6333", [*HOME, *(n for n in names if n not in HOME)],
                   number("QUESTIONS_PER_HOUR"), number("QUESTIONS_PER_DAY"))


class Limits:
    """How many questions may be asked. Each one costs money, and a public page is also visited by robots.

    Kept in memory: a restart forgets the counts. The limit on spending itself is set on the OpenRouter key."""

    def __init__(self, per_hour: int | None = None, per_day: int | None = None, clock: Callable[[], float] = time.time):
        self.per_hour, self.per_day, self.clock = per_hour, per_day, clock
        self.visitors: dict[str, deque[float]] = {}
        self.day, self.today = 0, 0
        self.one_at_a_time = Lock()

    def refuse(self, visitor: str) -> str | None:
        """Count a question, or say why it is refused."""
        with self.one_at_a_time:
            return self._refuse(visitor, self.clock())

    def _refuse(self, visitor: str, now: float) -> str | None:
        if (day := int(now // 86_400)) != self.day:
            self.day, self.today = day, 0
        self.visitors = {v: times for v, times in self.visitors.items() if times[-1] > now - 3600}
        times = self.visitors.get(visitor, deque())
        while times and times[0] <= now - 3600:
            times.popleft()
        if self.per_day is not None and self.today >= self.per_day:
            return "This site has answered all the questions it can for today. Come back tomorrow."
        if self.per_hour is not None and len(times) >= self.per_hour:
            return f"The limit is {self.per_hour} an hour for each visitor. Try again later."
        times.append(now)
        self.visitors[visitor] = times
        self.today += 1
        return None
