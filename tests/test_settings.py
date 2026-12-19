from mra.settings import Limits, Settings


def test_at_home_nothing_needs_to_be_set():
    s = Settings.read({})
    assert s.qdrant_url == "http://localhost:6333" and s.allowed_hosts == ["localhost", "127.0.0.1"]
    assert s.questions_per_hour is None and s.questions_per_day is None


def test_a_server_sets_its_own_values():
    s = Settings.read({"QDRANT_URL": "http://qdrant:6333", "ALLOWED_HOSTS": "mines.example.com, www.example.com",
                       "QUESTIONS_PER_HOUR": "10", "QUESTIONS_PER_DAY": "200"})
    assert s.qdrant_url == "http://qdrant:6333" and (s.questions_per_hour, s.questions_per_day) == (10, 200)
    assert s.allowed_hosts == ["localhost", "127.0.0.1", "mines.example.com", "www.example.com"]  # the health check calls localhost


def test_an_empty_value_counts_as_not_set():
    s = Settings.read({"QDRANT_URL": "", "ALLOWED_HOSTS": "", "QUESTIONS_PER_DAY": ""})
    assert s == Settings.read({})


class Clock:
    now = 1_000_000.0

    def __call__(self):
        return self.now


def test_one_visitor_cannot_ask_without_end():
    clock = Clock()
    limits = Limits(per_hour=2, per_day=None, clock=clock)
    assert [limits.refuse("a"), limits.refuse("a")] == [None, None]
    assert "hour" in limits.refuse("a")
    assert limits.refuse("b") is None  # another visitor is not affected
    clock.now += 3601
    assert limits.refuse("a") is None


def test_the_whole_site_has_a_daily_limit():
    clock = Clock()
    limits = Limits(per_hour=None, per_day=2, clock=clock)
    assert [limits.refuse("a"), limits.refuse("b")] == [None, None]
    assert "today" in limits.refuse("c")
    clock.now += 86_400
    assert limits.refuse("c") is None


def test_a_refused_question_is_not_counted_and_old_visitors_are_forgotten():
    clock = Clock()
    limits = Limits(per_hour=1, per_day=2, clock=clock)
    limits.refuse("a"), limits.refuse("a"), limits.refuse("a")
    assert limits.refuse("b") is None  # only one question of the day was used by "a"
    clock.now += 86_400
    limits.refuse("c")
    assert set(limits.visitors) == {"c"}
