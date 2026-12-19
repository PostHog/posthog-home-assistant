import asyncio

import pytest

from ha_posthog.sender import PostHogSender


class FakeResponse:
    def __init__(self, status: int) -> None:
        self.status = status

    async def text(self) -> str:
        return "error"

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class FakeSession:
    def __init__(self, statuses: list[int]) -> None:
        self.statuses = statuses
        self.posts: list[dict] = []

    def post(self, url, json, timeout):
        self.posts.append({"url": url, **json})
        return FakeResponse(self.statuses.pop(0))


def events(n: int) -> list[dict]:
    return [{"event": "e", "properties": {"i": i}} for i in range(n)]


def test_flush_sends_everything_in_batches():
    session = FakeSession([200, 200, 200])
    sender = PostHogSender(session, "https://eu.i.posthog.com/", "phc_x", max_batch=2)
    for e in events(5):
        sender.enqueue(e)

    asyncio.run(sender.flush())

    assert [len(p["batch"]) for p in session.posts] == [2, 2, 1]
    assert session.posts[0]["url"] == "https://eu.i.posthog.com/batch/"
    assert session.posts[0]["api_key"] == "phc_x"
    assert (sender.sent, sender.queued, sender.failures) == (5, 0, 0)


@pytest.mark.parametrize("failure", [500, ConnectionError("offline")])
def test_failed_batch_stays_queued_and_is_retried(failure):
    class FlakySession(FakeSession):
        def post(self, url, json, timeout):
            if isinstance(self.statuses[0], Exception):
                self.posts.append({"url": url, **json})
                raise self.statuses.pop(0)
            return super().post(url, json, timeout)

    session = FlakySession([200, failure, 200])
    sender = PostHogSender(session, "https://eu.i.posthog.com", "phc_x", max_batch=2)
    for e in events(4):
        sender.enqueue(e)

    asyncio.run(sender.flush())
    assert (sender.sent, sender.queued, sender.failures) == (2, 2, 1)
    assert sender.last_error

    asyncio.run(sender.flush())
    assert (sender.sent, sender.queued) == (4, 0)
    assert [p["properties"]["i"] for p in session.posts[-1]["batch"]] == [2, 3]
    assert sender.last_error is None


def test_full_queue_drops_oldest_and_counts_it():
    sender = PostHogSender(FakeSession([200]), "https://eu.i.posthog.com", "phc_x", max_queue=3)
    for e in events(5):
        sender.enqueue(e)

    assert sender.queued == 3
    assert sender.dropped == 2

    session = sender._session
    asyncio.run(sender.flush())
    assert [e["properties"]["i"] for e in session.posts[0]["batch"]] == [2, 3, 4]
