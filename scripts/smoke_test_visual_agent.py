"""Runs VisualAgent for real: renders the thread animation from a
real chain's data via Playwright.
"""
from dotenv import load_dotenv
load_dotenv()

from lib.supabase_client import get_client, get_or_create_brand
from agents.visual_agent import VisualAgent

db = get_client()
brand_id = get_or_create_brand(db)

chain_id = "6cb96d1a-3ac2-4c3b-9b5f-c30b57eee788"  # stop signs chain
chain = db.table("chains").select("*").eq("id", chain_id).execute().data[0]

productions = (
    db.table("productions")
    .select("*")
    .eq("chain_id", chain_id)
    .order("created_at", desc=True)
    .limit(1)
    .execute()
)
if not productions.data:
    raise RuntimeError("No production found for this chain -- run smoke_test_script_agent.py first.")
production = productions.data[0]
production_id = production["id"]
script_text = production["script_text"]
print("Rendering visual for production:", production_id)

agent = VisualAgent(brand_id=brand_id, production_id=production_id)
result = agent.run(
    production_id=production_id,
    chain=chain,
    script_text=script_text,
    domain="science",
    duration_seconds=15,
)
print("Agent result:", result)