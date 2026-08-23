"""Semi-automated: drafts verification sources via Gemini, then pulls
a real Wikipedia summary as an independent cross-check -- not a
generic router across the whole public-apis catalog (real, unscoped
complexity), just one well-chosen, always-available, freely queryable
general-knowledge source. The human reviewer sees both side by side
before approving; this agent still never approves anything itself,
per the Universe Bible's "nothing is invented" rule.
"""
from pathlib import Path

import requests

from agents.base_agent import BaseAgent
from lib.ai_client import call_gemini

PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "fact_verification.md"
WIKIPEDIA_TOPIC_PROMPT = "In three words or fewer, name the best Wikipedia article title to check this claim against: {claim}"


class VerificationAgent(BaseAgent):
    name = "verification_agent"

    def execute(self, chain_id: str, claim: str) -> dict:
        template = PROMPT_PATH.read_text()
        prompt = template.replace("[CLAIM]", claim)
        draft = call_gemini(prompt)

        wiki = self._fetch_wikipedia_crosscheck(claim)
        combined = draft
        if wiki:
            combined += (
                f"\n\n---\nWikipedia cross-check ({wiki['title']}):\n"
                f"{wiki['extract']}\nSource: {wiki['url']}"
            )

        self.db.table("chains").update({
            "sources": combined,
            "verification_status": "pending",
        }).eq("id", chain_id).execute()

        return {"chain_id": chain_id, "draft_verification": combined}

    def _fetch_wikipedia_crosscheck(self, claim: str):
        try:
            topic = call_gemini(WIKIPEDIA_TOPIC_PROMPT.format(claim=claim)).strip()
            resp = requests.get(
                f"https://en.wikipedia.org/api/rest_v1/page/summary/{topic.replace(' ', '_')}",
                timeout=10,
                headers={"User-Agent": "KausaStudioOS/1.0 (verification cross-check)"},
            )
            if resp.status_code != 200:
                return None
            data = resp.json()
            return {
                "title": data.get("title"),
                "extract": data.get("extract"),
                "url": data.get("content_urls", {}).get("desktop", {}).get("page"),
            }
        except Exception:
            return None