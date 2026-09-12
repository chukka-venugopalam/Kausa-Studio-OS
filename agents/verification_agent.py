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

        # Append to whatever sources already exist (idea_agent.py seeds real
        # ones at creation time) instead of clobbering them -- sources is
        # SUPPOSED to be a jsonb array of {type, url_or_ref} per schema.sql,
        # but idea_generation_structured.md doesn't strictly enforce that
        # shape in the prompt, so Gemini can legally return a plain string
        # or an array of strings instead. Normalize rather than crash --
        # this data shape drift is a real, separate issue in the prompt
        # itself (see prompts/idea_generation_structured.md), not something
        # to silently paper over without also flagging it there.
        existing = self.db.table("chains").select("sources").eq("id", chain_id).execute()
        raw_sources = (existing.data[0].get("sources") or []) if existing.data else []
        if isinstance(raw_sources, list):
            sources = raw_sources
        else:
            sources = [{"type": "idea_agent_seed", "url_or_ref": str(raw_sources)}]
        sources.append({"type": "verification_agent_draft", "url_or_ref": draft})

        wiki = self._fetch_wikipedia_crosscheck(claim)
        if wiki and wiki.get("url"):
            sources.append({
                "type": f"wikipedia_crosscheck: {wiki['title']}",
                "url_or_ref": f"{wiki['url']} -- {wiki['extract']}",
            })

        self.db.table("chains").update({
            "sources": sources,
            "verification_status": "pending",
        }).eq("id", chain_id).execute()

        return {"chain_id": chain_id, "draft_verification": sources}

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