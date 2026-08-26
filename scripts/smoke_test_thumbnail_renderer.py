"""Smoke test for lib/thumbnail_renderer.py. Pure rendering -- no
Supabase or Gemini needed, just Playwright. Renders a hardcoded
example chain so this runs immediately with zero setup beyond
`pip install playwright` + `playwright install chromium` (skip that
install step if visual_agent's smoke test already works for you --
same browser, already installed).
"""
from pathlib import Path

from lib.thumbnail_renderer import render_thumbnail

example_chain = {
    "hook_text": "Why \"The Great Wall Is Visible From Space\" Is Completely False",
    "node_1": "In 1754, an English antiquarian casually claimed a similar wall could be \"discerned at the Moon\"",
    "node_2": "In 1932, Ripley's Believe It or Not turned that guess into \"fact\" for millions of readers",
    "payoff": "Real astronauts confirm you can't see it -- it's only about 9 meters wide",
}

output_path = Path("output") / "smoke_test_thumbnail.png"
output_path.parent.mkdir(parents=True, exist_ok=True)

result = render_thumbnail(example_chain, str(output_path), domain="history")
print(f"Rendered thumbnail to: {result}")
print("Open it and check: headline readable, three nodes with a tan/brown (history) "
      "stroke color, gold thread connecting them, no leftover {{...}} text anywhere.")
