"""Dispatcher for agent-daily-pipeline.yml. Reads which agent to run
and its arguments from environment variables set by the workflow,
imports the matching class from agents/, and calls .run(). A registry
dict, not a growing if/elif chain -- same pattern you'll see again
once there are more than two agents to dispatch.
"""
from dotenv import load_dotenv
load_dotenv()

import json
import os

from lib.supabase_client import get_client
from agents.verification_agent import VerificationAgent
from agents.idea_agent import IdeaAgent
from agents.script_agent import ScriptAgent
from agents.archiving_agent import ArchivingAgent
from agents.experimentation_agent import ExperimentationAgent
from agents.publishing_agent import PublishingAgent
from agents.visual_agent import VisualAgent
from agents.analytics_agent import AnalyticsAgent
from agents.comment_mining_agent import CommentMiningAgent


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


def run_visual_agent(brand_id: str):
    # No chain/script_text env vars needed -- VisualAgent looks both up
    # from Supabase via production_id (see agents/visual_agent.py).
    kwargs = {"production_id": os.environ["PRODUCTION_ID"]}
    template_style = os.environ.get("TEMPLATE_STYLE")
    if template_style:
        kwargs["template_style"] = template_style
    return VisualAgent(brand_id=brand_id).run(**kwargs)


def run_analytics_agent(brand_id: str):
    # platform_metrics is fresh data from the YouTube/Instagram APIs, not
    # anything already in Supabase -- has to arrive as a payload, not an id.
    return AnalyticsAgent(brand_id=brand_id).run(
        episode_id=os.environ["EPISODE_ID"],
        platform_metrics=json.loads(os.environ["PLATFORM_METRICS_JSON"]),
    )


def run_comment_mining_agent(brand_id: str):
    # Same story as analytics: comments come fresh from the platform, not Supabase.
    return CommentMiningAgent(brand_id=brand_id).run(
        comments=json.loads(os.environ["COMMENTS_JSON"]),
        series_id=os.environ.get("SERIES_ID") or None,
    )


DISPATCH = {
    "verification_agent": run_verification_agent,
    "idea_agent": run_idea_agent,
    "script_agent": run_script_agent,
    "archiving_agent": run_archiving_agent,
    "experimentation_agent": run_experimentation_agent,
    "publishing_agent": run_publishing_agent,
    "visual_agent": run_visual_agent,
    "analytics_agent": run_analytics_agent,
    "comment_mining_agent": run_comment_mining_agent,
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