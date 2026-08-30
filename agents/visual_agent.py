"""Fully automated: generates the show's core animated visual asset
for a scripted production. Low-stakes to automate -- a bad render
just gets rerun, same logic as AnalyticsAgent.
"""
from pathlib import Path

from agents.base_agent import BaseAgent
from lib.visual_renderer import render_thread_animation


class VisualAgent(BaseAgent):
    name = "visual_agent"

    def execute(
        self,
        production_id: str,
        chain: dict,
        script_text: str,
        domain: str = "science",
        duration_seconds: float = 40.0,
        output_dir: str = "output",
        template_style: str = "default",
    ) -> dict:
        Path(output_dir).mkdir(exist_ok=True)
        output_path = f"{output_dir}/{production_id}_thread.webm"
        video_path = render_thread_animation(chain, script_text, output_path, domain, duration_seconds, template_style)

        self.db.table("productions").update({
            "visual_path": video_path,
        }).eq("id", production_id).execute()

        return {"production_id": production_id, "video_path": video_path}