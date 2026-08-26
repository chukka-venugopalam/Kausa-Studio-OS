"""Semi-automated: proposes and logs the week's single test variable.
Per ARCHITECTURE.md Section 3, proposing is cheap to automate but
adopting a permanent change stays a human call -- so this agent only
ever inserts a fresh `experiments` row (variable_tested + hypothesis).
It deliberately never sets result_summary/winner/adopted; deciding
those is a separate, later call made once enough data comes in.
"""
import json
from pathlib import Path

from agents.base_agent import BaseAgent
from lib.ai_client import call_gemini

PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "experiment_proposal.md"
HISTORY_LIMIT = 5


class ExperimentationAgent(BaseAgent):
    name = "experimentation_agent"

    def execute(self) -> dict:
        history = (
            self.db.table("experiments")
            .select("variable_tested,hypothesis,adopted")
            .eq("brand_id", self.brand_id)
            .order("started_at", desc=True)
            .limit(HISTORY_LIMIT)
            .execute()
        )
        recent = history.data or []

        template = PROMPT_PATH.read_text()
        prompt = template.replace("{recent_experiments}", json.dumps(recent))
        raw = call_gemini(prompt)
        proposal = self._parse_proposal(raw)

        row = self.db.table("experiments").insert({
            "brand_id": self.brand_id,
            "variable_tested": proposal["variable_tested"],
            "hypothesis": proposal["hypothesis"],
        }).execute()

        return {"experiment_id": row.data[0]["id"], **proposal}

    @staticmethod
    def _parse_proposal(raw: str) -> dict:
        # Same defensive fence-stripping as IdeaAgent._parse_chains --
        # Gemini sometimes wraps JSON in markdown fences despite
        # instructions not to.
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("```")[1]
            if cleaned.startswith("json"):
                cleaned = cleaned[4:]
        return json.loads(cleaned.strip())
