"""Thin wrapper around the Supabase Python client.

Reads credentials from environment variables so the same code runs
identically in GitHub Actions, locally, or anywhere else -- never
hardcode a URL or key here or anywhere else in this repo.
"""
import os
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError

from supabase import create_client, Client

_client = None


def get_client() -> Client:
    global _client
    if _client is None:
        url = os.environ["SUPABASE_URL"]
        key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
        _client = create_client(url, key)
    return _client


def call_with_timeout(fn, timeout_seconds: float = 15.0, max_retries: int = 3):
    """Runs a blocking call with a real timeout and retry.

    supabase-py's own ClientOptions timeout parameter has a genuinely
    messy history across versions -- confirmed bugs, including a
    regression as recent as late 2025 -- so this is handled at a
    level this project fully controls instead of trusting that
    library setting to behave consistently. Uses a thread + future
    rather than signal.alarm, since alarm-based timeouts don't work
    on Windows.
    """
    last_exc = None
    for attempt in range(max_retries):
        executor = ThreadPoolExecutor(max_workers=1)
        future = executor.submit(fn)
        try:
            result = future.result(timeout=timeout_seconds)
            executor.shutdown(wait=False)
            return result
        except FutureTimeoutError:
            last_exc = TimeoutError(f"Call timed out after {timeout_seconds}s")
            executor.shutdown(wait=False)
        except Exception as exc:
            last_exc = exc
            executor.shutdown(wait=False)
        if attempt < max_retries - 1:
            time.sleep(2 ** attempt)
    raise last_exc


def get_or_create_brand(db, slug: str = "kausa-test", name: str = "Kausa") -> str:
    """Looks up a brand by slug, creating it if needed. Wrapped with
    a real timeout + retry -- this exact call has now stalled
    indefinitely on a network blip twice across this project.
    """
    def _lookup():
        existing = db.table("brands").select("*").eq("slug", slug).execute()
        if existing.data:
            return existing.data[0]["id"]
        created = db.table("brands").insert({"name": name, "slug": slug}).execute()
        return created.data[0]["id"]

    return call_with_timeout(_lookup, timeout_seconds=15.0, max_retries=3)