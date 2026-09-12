"""Runs the actual content pipeline end-to-end against real Supabase +
Gemini: Idea -> Verification -> Script -> Visual -> outro append.
Chains real IDs between steps instead of testing each agent in
isolation (that's what the other smoke_test_*.py files are for).

Two points below simulate a human approval gate that's a deliberate,
permanent manual step in production (see ARCHITECTURE.md Section 3) --
each is clearly marked "TEST-ONLY BYPASS". This script exists to prove
the pipeline's *mechanics* work end-to-end, not to demonstrate
auto-approving content, which the architecture is explicitly against.

Safe to re-run: episode_number auto-increments per brand+season,
same pattern as smoke_test_script_agent.py.

Usage:
    python -m scripts.smoke_test_full_pipeline
"""
from dotenv import load_dotenv
load_dotenv()

from datetime import datetime, timezone
from pathlib import Path

from lib.supabase_client import get_client
from lib.video_assembly import append_outro
from agents.idea_agent import IdeaAgent
from agents.verification_agent import VerificationAgent
from agents.script_agent import ScriptAgent
from agents.visual_agent import VisualAgent

db = get_client()

existing_brand = db.table("brands").select("*").eq("slug", "kausa-test").execute()
if existing_brand.data:
    brand_id = existing_brand.data[0]["id"]
else:
    brand_id = db.table("brands").insert(
        {"name": "Kausa", "slug": "kausa-test"}
    ).execute().data[0]["id"]
print("brand_id:", brand_id)

print("\n== Step 1: IdeaAgent (real Gemini call) ==")
idea_result = IdeaAgent(brand_id=brand_id).run(series_name="Science")
chain_id = idea_result["inserted_chain_ids"][0]
chain = db.table("chains").select("*").eq("id", chain_id).execute().data[0]
print("chain_id:", chain_id)
print("hook:", chain["hook_text"])

print("\n== Step 2: VerificationAgent (real Gemini call) ==")
claim = f"{chain['node_1']} leads to {chain['node_2']}, resulting in: {chain['payoff']}"
verification_result = VerificationAgent(brand_id=brand_id).run(chain_id=chain_id, claim=claim)
print("sources drafted:", len(verification_result["draft_verification"]))

# TEST-ONLY BYPASS: in production a person reads the drafted sources above
# and approves before this flips from 'pending'. Not something to automate
# for real. Recorded as such rather than left looking like a real approval.
db.table("chains").update({
    "verification_status": "verified",
    "verified_at": datetime.now(timezone.utc).isoformat(),
    "verified_by": "smoke_test_full_pipeline.py (simulated, not a real approval)",
}).eq("id", chain_id).execute()
print("(TEST-ONLY BYPASS) verification_status -> verified")

print("\n== Step 3: create a productions row ==")
existing_productions = (
    db.table("productions")
    .select("episode_number")
    .eq("brand_id", brand_id)
    .eq("season_number", 1)
    .order("episode_number", desc=True)
    .limit(1)
    .execute()
)
next_episode = (
    existing_productions.data[0]["episode_number"] + 1
    if existing_productions.data else 1
)
production_id = db.table("productions").insert({
    "brand_id": brand_id,
    "chain_id": chain_id,
    "season_number": 1,
    "episode_number": next_episode,
}).execute().data[0]["id"]
print("production_id:", production_id, "| season 1, episode", next_episode)

print("\n== Step 4: ScriptAgent (real Gemini call) ==")
chain_summary = (
    f"Hook: {chain['hook_text']}\n"
    f"Node 1: {chain['node_1']}\n"
    f"Node 2: {chain['node_2']}\n"
    f"Payoff: {chain['payoff']}"
)
script_result = ScriptAgent(brand_id=brand_id, production_id=production_id).run(
    production_id=production_id,
    chain_summary=chain_summary,
)
print("script drafted,", len(script_result["draft_script"]), "chars")

# TEST-ONLY BYPASS: a person reviews the draft script above before status
# advances to 'scripted'. VisualAgent doesn't actually check this status,
# so this line is here for state-machine consistency, not because the
# next step needs it.
db.table("productions").update({"status": "scripted"}).eq("id", production_id).execute()
print("(TEST-ONLY BYPASS) status -> scripted")

print("\n== Step 5: VisualAgent (Playwright render, no Gemini call) ==")
visual_result = VisualAgent(brand_id=brand_id, production_id=production_id).run(
    production_id=production_id,
)
print("rendered:", visual_result["video_path"])

print("\n== Step 6: append the branded outro (ffmpeg) ==")
main_video = visual_result["video_path"]
final_path = str(Path(main_video).with_name(Path(main_video).stem + "_with_outro.mp4"))
append_outro(main_video, final_path)
print("final video:", final_path)

print("\n=== DONE ===")
print("production_id:", production_id)
print("final video with outro:", final_path)
print("Open that file and check it — actual playback is the only real check.")