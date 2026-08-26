"""Runs PublishingAgent for real against Supabase, but the actual
upload is intentionally unimplemented (see agents/publishing_agent.py
docstring -- needs real YouTube/Instagram credentials this repo
doesn't have yet). This smoke test only confirms the idempotency
check and DB wiring work; it expects a NotImplementedError from the
upload step itself, and treats that as a pass, not a failure.
"""
from dotenv import load_dotenv
load_dotenv()

from lib.supabase_client import get_client, get_or_create_brand
from agents.publishing_agent import PublishingAgent

db = get_client()
brand_id = get_or_create_brand(db)
print("Using brand:", brand_id)

production = db.table("productions").insert({
    "brand_id": brand_id,
    "season_number": 1,
    "episode_number": 9999,  # high number to avoid colliding with real episodes
    "status": "edited",
}).execute()
production_id = production.data[0]["id"]
print("Seeded production (status=edited):", production_id)

agent = PublishingAgent(brand_id=brand_id)
try:
    result = agent.run(
        production_id=production_id,
        video_path="does-not-exist.webm",
        thumbnail_path="does-not-exist.png",
        title="Smoke test episode",
    )
    print("Unexpected success (upload should still be blocked):", result)
except NotImplementedError as e:
    print("Expected BLOCKER reached cleanly -- idempotency check and DB wiring work:")
    print(" ", e)
