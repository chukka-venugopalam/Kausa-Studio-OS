import html
from pathlib import Path

from playwright.sync_api import sync_playwright

from lib.visual_renderer import DOMAIN_COLORS, _wrap_svg_text

TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "assets" / "thumbnail.html"


def render_thumbnail(chain, output_path, domain="science"):
    """Render a static 1920x1080 thumbnail for a chain (hero shot: full thread drawn,
    all three nodes revealed, hook_text as the clickbait headline). Mirrors the visual
    system in render_thread_animation() so thumbnail and video read as the same show.

    chain: dict with 'hook_text', 'node_1', 'node_2', 'payoff' (matches the `chains` table).
    output_path: destination path; extension (.png recommended) determines the image format.
    domain: same domain key used by render_thread_animation(), e.g. "science", "history".
    """
    domain_color = DOMAIN_COLORS.get(domain, DOMAIN_COLORS["science"])

    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    page_html = (
        template
        .replace("{{DOMAIN_COLOR}}", domain_color)
        .replace("{{NODE_1_SHORT}}", _wrap_svg_text(html.escape(chain["node_1"]), x=200))
        .replace("{{NODE_2_SHORT}}", _wrap_svg_text(html.escape(chain["node_2"]), x=960))
        .replace("{{PAYOFF_SHORT}}", _wrap_svg_text(html.escape(chain["payoff"]), x=1720))
        .replace("{{HEADLINE}}", html.escape(chain["hook_text"]))
    )

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_html = output_path.with_suffix(".html")
    temp_html.write_text(page_html, encoding="utf-8")

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.goto(f"file://{temp_html.resolve()}")
        page.screenshot(path=str(output_path))
        browser.close()

    return str(output_path)
