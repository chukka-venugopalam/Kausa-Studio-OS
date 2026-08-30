"""Dispatcher for agent-daily-pipeline.yml. Reads which agent to run
and its arguments from environment variables set by the workflow,
imports the matching class from agents/, and calls .run(). A registry
dict, not a growing if/elif chain -- same pattern you'll see again
once there are more than two agents to dispatch.
"""
from dotenv import load_dotenv
load_dotenv()

import os

from lib.supabase_client import get_client
from agents.verification_agent import VerificationAgent
from agents.idea_agent import IdeaAgent
from agents.script_agent import ScriptAgent
from agents.archiving_agent import ArchivingAgent
from agents.experimentation_agent import ExperimentationAgent
from agents.publishing_agent import PublishingAgent

# NOT wired here yet, on purpose: analytics_agent (needs platform_metrics: dict),
# visual_agent (needs chain: dict), comment_mining_agent (needs comments: list).
# All three take a required dict/list, not flat strings -- dispatching them from
# a GitHub Actions env var needs a real decision (JSON-encode into one env var
# and json.loads it here? call them a different way entirely, e.g. chained
# in-process after script_agent instead of via a fresh dispatch?) rather than a
# guess. Flagged for Venugopal, not yet resolved.


def get_or_create_brand_id() -> str:
    db = get_client()
    existing = db.table("brands").select("*").eq("slug", "kausa-test").execute()
    if existing.data:
        return existing.data[0]["id"]
    created = db.table("brands").insert({"name": "Kausa", "slug": "kausa-test"}).execute()
    return created.data[0]["id"]


def run_verification_agent(brand_id: str):
    return VerificationAgent(brand_id=brand_id).run(
        chain_id=os.environ["CHAIN_ID"],
        claim=os.environ["CLAIM"],
    )


def run_idea_agent(brand_id: str):
    return IdeaAgent(brand_id=brand_id).run(
        series_name=os.environ["SERIES_NAME"],
    )


def run_script_agent(brand_id: str):
    return ScriptAgent(brand_id=brand_id).run(
        production_id=os.environ["PRODUCTION_ID"],
        chain_summary=os.environ["CHAIN_SUMMARY"],
    )


def run_archiving_agent(brand_id: str):
    return ArchivingAgent(brand_id=brand_id).run(
        production_id=os.environ["PRODUCTION_ID"],
        title=os.environ["TITLE"],
        youtube_url=os.environ.get("YOUTUBE_URL") or None,
        instagram_url=os.environ.get("INSTAGRAM_URL") or None,
    )


def run_experimentation_agent(brand_id: str):
    return ExperimentationAgent(brand_id=brand_id).run()


def run_publishing_agent(brand_id: str):
    return PublishingAgent(brand_id=brand_id).run(
        production_id=os.environ["PRODUCTION_ID"],
        video_path=os.environ["VIDEO_PATH"],
        thumbnail_path=os.environ["THUMBNAIL_PATH"],
        title=os.environ["TITLE"],
        description=os.environ.get("DESCRIPTION", ""),
    )


DISPATCH = {
    "verification_agent": run_verification_agent,
    "idea_agent": run_idea_agent,
    "script_agent": run_script_agent,
    "archiving_agent": run_archiving_agent,
    "experimentation_agent": run_experimentation_agent,
    "publishing_agent": run_publishing_agent,
}


def main():
    agent_name = os.environ["AGENT_NAME"]
    handler = DISPATCH.get(agent_name)
    if handler is None:
        raise ValueError(f"No dispatch logic for: {agent_name}")

    brand_id = get_or_create_brand_id()
    result = handler(brand_id)
    print("Agent result:", result)


if __name__ == "__main__":
    main()