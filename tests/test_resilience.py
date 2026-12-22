"""Attesa della rete, avviso rimandato e oscuramento dei segreti (nessuna rete reale)."""
import logging
from pathlib import Path

from saved_radar.resilience import (
    ScrubbingFormatter,
    pop_pending_alert,
    save_pending_alert,
    scrub_secrets,
    wait_for_network,
)


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def test_returns_immediately_when_network_is_up() -> None:
    fake = FakeClock()
    assert wait_for_network([("x", 443)], check=lambda _: True, sleep=fake.sleep, clock=fake.clock)
    assert fake.sleeps == []


def test_waits_until_network_comes_back() -> None:
    fake = FakeClock()
    answers = iter([False, False, True])
    ok = wait_for_network(
        [("x", 443)], 600, 10, check=lambda _: next(answers), sleep=fake.sleep, clock=fake.clock
    )
    assert ok
    assert fake.sleeps == [10, 10]


def test_gives_up_after_max_wait() -> None:
    fake = FakeClock()
    ok = wait_for_network(
        [("x", 443)], 60, 10, check=lambda _: False, sleep=fake.sleep, clock=fake.clock
    )
    assert not ok
    assert sum(fake.sleeps) <= 60


def test_telegram_token_is_masked() -> None:
    url = "https://api.telegram.org/bot111222333:AAinventatoXXXXXXXXXXXXXXXXXXXXXXXXX/sendMessage"
    masked = scrub_secrets(f"Max retries exceeded with url: {url}")
    assert "AAinventato" not in masked and "111222333" not in masked
    assert "/bot<TOKEN>/sendMessage" in masked


def test_api_keys_are_masked() -> None:
    for key in ("sk-ant-api03-abcdefghijklmnop", "sk-proj-abcdefghijklmnop"):
        assert "abcdefghij" not in scrub_secrets(f"key {key}")


def test_formatter_masks_secrets_in_tracebacks() -> None:
    try:
        raise RuntimeError("url /bot123456789:ABCdefGHIjklMNOpqrSTUvwxYZ1234/sendMessage")
    except RuntimeError:
        import sys
        record = logging.LogRecord("t", logging.ERROR, __file__, 1, "boom", None, sys.exc_info())
    out = ScrubbingFormatter("%(message)s").format(record)
    assert "ABCdef" not in out and "/bot<TOKEN>" in out


def test_pending_alert_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / "data" / "pending_alert.txt"
    assert pop_pending_alert(path) == ""
    save_pending_alert(path, "primo avviso")
    save_pending_alert(path, "secondo avviso")
    assert pop_pending_alert(path) == "primo avviso\nsecondo avviso"
    assert not path.exists()
