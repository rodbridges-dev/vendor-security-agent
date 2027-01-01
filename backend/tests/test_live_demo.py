"""The public Run button: its limits, its off switch, and what it sends back."""

import json
import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import live_demo
from app.main import app
from demo.record_run import COMPANY_TOOL, VENDOR_TOOL
from tests.test_record_run import FakeEric, scripted_agent  # noqa: F401

DATABASE_URL = os.environ["TEST_DATABASE_URL"]
client = TestClient(app)


@pytest.fixture(autouse=True)
def demo_on(monkeypatch):
    monkeypatch.setenv("LIVE_DEMO", "on")
    monkeypatch.setenv("SHOWCASE_API_KEY", "test-showcase-key")
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)
    monkeypatch.setattr(live_demo, "EricClient", FakeEric)
    yield
    with psycopg.connect(DATABASE_URL) as connection:
        connection.execute("DELETE FROM demo_runs")


@pytest.fixture
def quick_runs(monkeypatch):
    """Skip the agent, for tests that are only about the limits."""
    monkeypatch.setattr(live_demo, "record", lambda *args, **kwargs: {})


def press_run(address="1.1.1.1"):
    return client.post("/api/v1/demo/run", headers={"X-Forwarded-For": address})


def events_from(response):
    return [json.loads(line) for line in response.text.splitlines()]


def test_steps_arrive_one_by_one_and_then_the_report(scripted_agent):  # noqa: F811
    scripted_agent([COMPANY_TOOL], [VENDOR_TOOL])

    events = events_from(press_run())

    assert [event["type"] for event in events] == [
        "tools_offered",
        "tool_call",
        "tool_call",
        "finished",
    ]
    assert events[-1]["run"]["report"]["summary"] == "ok"


def test_a_failed_run_says_nothing_about_why(monkeypatch):
    def crash(*args, **kwargs):
        raise RuntimeError("a private detail")

    monkeypatch.setattr(live_demo, "record", crash)

    assert events_from(press_run()) == [{"type": "failed"}]


def test_each_visitor_gets_three_runs(quick_runs):
    codes = [press_run("1.1.1.1").status_code for _ in range(4)]

    assert codes == [200, 200, 200, 429]
    assert press_run("2.2.2.2").status_code == 200


def test_a_faked_address_does_not_give_more_runs(quick_runs):
    codes = [press_run(f"9.9.9.{n}, 1.1.1.1").status_code for n in range(4)]

    assert codes == [200, 200, 200, 429]


def test_everyone_together_gets_twenty_runs(quick_runs):
    codes = [press_run(f"1.1.1.{n}").status_code for n in range(21)]

    assert codes == [200] * 20 + [429]


def test_runs_from_yesterday_do_not_count(quick_runs):
    with psycopg.connect(DATABASE_URL) as connection:
        connection.execute(
            "INSERT INTO demo_runs SELECT 'someone', now() - interval '25 hours' "
            "FROM generate_series(1, 20)"
        )

    assert press_run().status_code == 200


def test_the_address_itself_is_not_stored(quick_runs):
    press_run("1.1.1.1")

    with psycopg.connect(DATABASE_URL) as connection:
        (visitor,) = connection.execute("SELECT visitor FROM demo_runs").fetchone()
    assert "1.1.1.1" not in visitor


@pytest.mark.parametrize("setting", [None, "", "off"])
def test_it_is_off_unless_switched_on(monkeypatch, quick_runs, setting):
    if setting is None:
        monkeypatch.delenv("LIVE_DEMO")
    else:
        monkeypatch.setenv("LIVE_DEMO", setting)

    assert press_run().status_code == 503


def test_only_our_page_may_read_the_answer(quick_runs):
    def allowed_origin(page):
        response = client.post("/api/v1/demo/run", headers={"Origin": page})
        return response.headers.get("access-control-allow-origin")

    assert allowed_origin("https://rodbridges.com") == "https://rodbridges.com"
    assert allowed_origin("https://rodbridges.web.app") == "https://rodbridges.web.app"
    assert allowed_origin("https://example.com") is None
