"""Semi-automated: scores viewer-submitted ideas from comments. Per
ARCHITECTURE.md Section 3, scoring itself is cheap to automate, but
nothing this agent inserts skips review -- every row lands at the
same verification_status = 'pending' as any other path into `chains`,
so a low-effort or bad-faith submission still can't reach canon
unreviewed.

Comments come in as plain (author, text) pairs rather than being
fetched here -- keeps execute() testable without a live video to pull
real comments from. _fetch_youtube_comments() is the real fetch path
for once an episode actually exists; wire it in once there's a
video_id to call it with.

ASSUMPTION: MIN_SCORE_TO_INSERT=6 is an arbitrary cutoff, not a
specified rule -- tune it once you see what real scores look like.
"""
import json
from pathlib import Path

import requests

from agents.base_agent import BaseAgent
from lib.ai_client import call_gemini

PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "comment_scoring.md"
MIN_SCORE_TO_INSERT = 6


class CommentMiningAgent(BaseAgent):
    name = "comment_mining_agent"

    def execute(self, comments: list, series_id: str = None) -> dict:
        if not comments:
            return {"scored": [], "inserted_chain_ids": []}

        template = PROMPT_PATH.read_text()
        prompt = template.replace("{comments_json}", json.dumps(comments))
        raw = call_gemini(prompt)
        scored = self._parse_scored(raw)

        inserted = []
        for idea in scored:
            if idea.get("score", 0) < MIN_SCORE_TO_INSERT:
                continue
            row = self.db.table("chains").insert({
                "brand_id": self.brand_id,
                "series_id": series_id,
                "hook_text": idea["hook_text"],
                "node_1": idea["node_1"],
                "node_2": idea["node_2"],
                "payoff": idea["payoff"],
                "credited_suggester": idea["author"],
            }).execute()
            inserted.append(row.data[0]["id"])
            self._credit_contributor(idea["author"])

        return {"scored": scored, "inserted_chain_ids": inserted}

    def _credit_contributor(self, username: str):
        existing = (
            self.db.table("contributors")
            .select("id,credited_chain_count")
            .eq("brand_id", self.brand_id)
            .eq("platform_username", username)
            .execute()
        )
        if existing.data:
            row = existing.data[0]
            self.db.table("contributors").update({
                "credited_chain_count": row["credited_chain_count"] + 1,
            }).eq("id", row["id"]).execute()
        else:
            self.db.table("contributors").insert({
                "brand_id": self.brand_id,
                "platform_username": username,
                "credited_chain_count": 1,
            }).execute()

    @staticmethod
    def _parse_scored(raw: str) -> list:
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("```")[1]
            if cleaned.startswith("json"):
                cleaned = cleaned[4:]
        return json.loads(cleaned.strip())

    @staticmethod
    def _fetch_youtube_comments(video_id: str, api_key: str) -> list:
        """Real fetch path for once an episode exists -- not exercised by
        execute() above. YOUTUBE_API_KEY is already scaffolded in
        .env.example; this just isn't wired to a real video_id yet."""
        resp = requests.get(
            "https://www.googleapis.com/youtube/v3/commentThreads",
            params={
                "part": "snippet",
                "videoId": video_id,
                "key": api_key,
                "maxResults": 100,
                "textFormat": "plainText",
            },
            timeout=10,
        )
        resp.raise_for_status()
        items = resp.json().get("items", [])
        return [
            {
                "author": item["snippet"]["topLevelComment"]["snippet"]["authorDisplayName"],
                "text": item["snippet"]["topLevelComment"]["snippet"]["textDisplay"],
            }
            for item in items
        ]
