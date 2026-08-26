"""Fully automated *after* one human confirm -- per ARCHITECTURE.md
Section 3, the creative risk is already resolved by this point, so
the confirm step (done by whatever calls this agent -- e.g. an n8n
manual-trigger step) is cheap insurance against the pipeline's one
genuinely irreversible action. Agents run as stateless, unattended
jobs (Section 5), so the confirm has to happen before this is
invoked, not inside it.

Idempotency per ARCHITECTURE.md Section 6: checks productions.status
before ever calling an upload API, so a retry can never double-publish.

BLOCKER -- the actual upload calls are not implemented. Both need real
setup decisions this repo has no record of:
  - YouTube: OAuth2 (installed-app + stored refresh token, or a
    service account?) against a real Google Cloud project + channel.
  - Instagram: a Graph API long-lived token tied to a real Instagram
    Business account, plus its two-step create-container-then-publish
    flow.
Writing working code for either means inventing credential/flow
choices with no basis -- see the two _upload_to_* methods below for
exactly what's needed to finish this for real.
"""
from agents.base_agent import BaseAgent


class PublishingAgent(BaseAgent):
    name = "publishing_agent"

    def execute(self, production_id: str, video_path: str, thumbnail_path: str,
                title: str, description: str = "") -> dict:
        production = (
            self.db.table("productions")
            .select("status")
            .eq("id", production_id)
            .execute()
        )
        if not production.data:
            raise ValueError(f"No production found for id={production_id}")
        if production.data[0]["status"] == "published":
            return {"production_id": production_id, "status": "already_published", "skipped": True}

        youtube_url = self._upload_to_youtube(video_path, thumbnail_path, title, description)
        instagram_url = self._upload_to_instagram(video_path, thumbnail_path, title)

        episode = self.db.table("episodes").insert({
            "production_id": production_id,
            "youtube_url": youtube_url,
            "instagram_url": instagram_url,
            "title": title,
            "description": description,
        }).execute()

        self.db.table("productions").update(
            {"status": "published"}
        ).eq("id", production_id).execute()

        return {
            "production_id": production_id,
            "episode_id": episode.data[0]["id"],
            "youtube_url": youtube_url,
            "instagram_url": instagram_url,
        }

    def _upload_to_youtube(self, video_path: str, thumbnail_path: str, title: str, description: str) -> str:
        raise NotImplementedError(
            "BLOCKER: needs a real OAuth2 setup decision (installed-app + "
            "refresh token vs. service account) against an actual Google "
            "Cloud project and YouTube channel before this can be written "
            "for real, not guessed at."
        )

    def _upload_to_instagram(self, video_path: str, thumbnail_path: str, title: str) -> str:
        raise NotImplementedError(
            "BLOCKER: needs a real Instagram Business account + long-lived "
            "Graph API token before this can be written for real -- the "
            "actual flow is a two-step create-container-then-publish call."
        )
