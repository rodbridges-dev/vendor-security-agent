"""The public "Run" button: anyone can start a run, within limits.

It takes no input. It always checks the made-up vendor, Acme Analytics.
"""

import hashlib
import json
import logging
import os
from queue import Queue
from threading import Thread

import psycopg
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.clients.eric import EricClient
from demo.record_run import record, require_nothing_private

logger = logging.getLogger(__name__)
router = APIRouter()

RUNS_PER_VISITOR = 3
RUNS_PER_DAY = 20

PAGE_ADDRESSES = [
    "https://rodbridges.com",
    "https://rodbridges.web.app",
    "https://rodbridges.firebaseapp.com",
    "http://localhost:4000",
]


def visitor_id(request: Request) -> str:
    """Scramble the visitor's IP address, so we never store the address itself."""
    # Cloud Run adds the real address last. Anything before it can be faked.
    forwarded = request.headers.get("X-Forwarded-For", "")
    address = forwarded.split(",")[-1].strip() or request.client.host
    secret = os.environ["SHOWCASE_API_KEY"]
    return hashlib.sha256((secret + address).encode()).hexdigest()


def use_one_run(visitor: str) -> None:
    """Count this run, or refuse it if a limit was reached in the last 24 hours."""
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        # One visitor at a time, so two clicks can't both take the last run.
        connection.execute("SELECT pg_advisory_xact_lock(20261231)")
        rows = connection.execute(
            "SELECT visitor FROM demo_runs "
            "WHERE started_at > now() - interval '24 hours'"
        ).fetchall()
        visitors = [row[0] for row in rows]

        if len(visitors) >= RUNS_PER_DAY:
            raise HTTPException(429, "Today's live runs are used up. Try tomorrow.")
        if visitors.count(visitor) >= RUNS_PER_VISITOR:
            raise HTTPException(429, "You've used your live runs for today.")

        connection.execute("INSERT INTO demo_runs (visitor) VALUES (%s)", (visitor,))


def run_and_stream():
    """Run the agent in the background and send each step as it happens."""
    events = Queue()

    def run_agent():
        try:
            result = record("live", EricClient(), on_step=events.put)
            events.put({"type": "finished", "run": result})
        except Exception:
            logger.exception("Live demo run failed")
            events.put({"type": "failed"})

    Thread(target=run_agent).start()

    while True:
        event = events.get()
        line = json.dumps(event)
        require_nothing_private(line)
        yield line + "\n"
        if event["type"] in ("finished", "failed"):
            return


@router.post("/api/v1/demo/run")
def run_demo(request: Request) -> StreamingResponse:
    if os.environ.get("LIVE_DEMO") != "on":
        raise HTTPException(503, "Live runs are turned off right now.")

    use_one_run(visitor_id(request))
    return StreamingResponse(run_and_stream(), media_type="application/x-ndjson")
