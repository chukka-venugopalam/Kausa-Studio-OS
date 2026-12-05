import html
import json
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "assets" / "thread_animation.html"
DOMAIN_COLORS = {"science": "#2a9d8f", "history": "#b08968", "culture": "#c9184a", "language": "#5b5f97"}


def _wrap_svg_text(text, x, max_chars_per_line=20, max_lines=2, line_height=38):
    words = text.split()
    lines, current = [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= max_chars_per_line:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    truncated = len(lines) > max_lines
    lines = lines[:max_lines]
    if truncated:
        lines[-1] = lines[-1].rstrip() + "…"
    return "".join(f'<tspan x="{x}" dy="{0 if i == 0 else line_height}">{html.escape(l, quote=False)}</tspan>' for i, l in enumerate(lines))


def _parse_script_sections(script_text):
    parts = re.split(r'\*\*(.+?)\*\*', script_text)
    sections = []
    for i in range(1, len(parts), 2):
        label = parts[i].strip()
        text = parts[i + 1].strip() if i + 1 < len(parts) else ""
        if text:
            sections.append((label, text))
    return sections


def _beat_roles(n):
    """Templates trigger node reveals / thread draw by matching the phase
    label against fixed beat names ('cold open', 'node 1', 'payoff', ...).
    Scripts now choose their own section labels and count, so map sections
    to beat roles by POSITION: first = hook (reveals the surprising node),
    last body section before a close = payoff. prompts/script_writing.md
    enforces that order."""
    if n <= 1:
        return ["Payoff"]
    if n == 2:
        return ["Cold Open", "Payoff"]
    if n == 3:
        return ["Cold Open", "Node 1", "Payoff"]
    middle_pool = ["Node 1", "Node 2", "Curiosity", "Bridge"]
    k = n - 3
    middles = {1: ["Node 1"], 2: ["Node 1", "Node 2"]}.get(k)
    if middles is None:
        middles = ["Curiosity", "Node 1", "Node 2"] + ["Bridge"] * (k - 3)
    return ["Cold Open"] + middles + ["Payoff", "CTA"]


def _compute_phase_durations_ms(sections, total_duration_s, min_duration_s=3.0):
    word_counts = [len(text.split()) for _, text in sections]
    total_words = sum(word_counts) or 1
    n = len(sections)
    proportional = [(wc / total_words) * total_duration_s for wc in word_counts]

    # If the floor can't fit for every section no matter how time is split,
    # enforcing it is impossible -- drop it and use pure proportional
    # timing instead of collapsing every section to one identical value.
    if n * min_duration_s > total_duration_s:
        return [round(d * 1000) for d in proportional]

    below = [i for i, d in enumerate(proportional) if d < min_duration_s]
    if not below:
        return [round(d * 1000) for d in proportional]

    # Floor is feasible overall: bring under-floor sections up to the floor,
    # and take that time only from sections that have room above their own
    # floor (proportional to how much room each has) -- so the rescale can
    # never push an already-floored section back below its floor, unlike a
    # blanket rescale of every value.
    above = [i for i, d in enumerate(proportional) if d >= min_duration_s]
    deficit = sum(min_duration_s - proportional[i] for i in below)
    above_room = sum(proportional[i] - min_duration_s for i in above) or 1

    final = list(proportional)
    for i in below:
        final[i] = min_duration_s
    for i in above:
        room = proportional[i] - min_duration_s
        final[i] = min_duration_s + room - (room / above_room) * deficit

    return [round(d * 1000) for d in final]


TEMPLATE_PATHS = {
    "default": TEMPLATE_PATH,
    "ledger": Path(__file__).resolve().parent.parent / "assets" / "thread_animation_ledger.html",
    "field_notes": Path(__file__).resolve().parent.parent / "assets" / "thread_animation_field_notes.html",
    "glass_ledger": Path(__file__).resolve().parent.parent / "assets" / "thread_animation_glass_ledger.html",
    "field_guide": Path(__file__).resolve().parent.parent / "assets" / "thread_animation_field_guide.html",
    "chalkboard": Path(__file__).resolve().parent.parent / "assets" / "thread_animation_chalkboard.html",
    "blueprint": Path(__file__).resolve().parent.parent / "assets" / "thread_animation_blueprint.html",
    "neonnoir": Path(__file__).resolve().parent.parent / "assets" / "thread_animation_neonnoir.html",
    "observatory": Path(__file__).resolve().parent.parent / "assets" / "thread_animation_observatory.html",
    "watercolor": Path(__file__).resolve().parent.parent / "assets" / "thread_animation_watercolor.html",
}
# These templates render node labels as HTML text (CSS auto-wraps a
# fixed-width div) rather than SVG <text>/<tspan> -- feeding them
# _wrap_svg_text()'s tspan markup would render as broken literal tags.
HTML_LABEL_TEMPLATES = {"glass_ledger"}


def render_thread_animation(chain, script_text, output_path, domain="science", duration_seconds=40.0, template_style="default"):
    sections = _parse_script_sections(script_text)
    if not sections:
        sections = [("Payoff", chain.get("payoff", ""))]
    durations_ms = _compute_phase_durations_ms(sections, duration_seconds)
    roles = _beat_roles(len(sections))
    phases = [
        {"label": role, "title": l, "text": t, "duration_ms": d}
        for role, (l, t), d in zip(roles, sections, durations_ms)
    ]

    template_path = TEMPLATE_PATHS.get(template_style, TEMPLATE_PATHS["default"])
    template = template_path.read_text(encoding="utf-8")

    if template_style in HTML_LABEL_TEMPLATES:
        node_1_label = html.escape(chain["node_1"])
        node_2_label = html.escape(chain["node_2"])
        payoff_label = html.escape(chain["payoff"])
    else:
        node_1_label = _wrap_svg_text(chain["node_1"], x=200)
        node_2_label = _wrap_svg_text(chain["node_2"], x=960)
        payoff_label = _wrap_svg_text(chain["payoff"], x=1720)

    html_out = (
        template.replace("#2a9d8f", DOMAIN_COLORS.get(domain, "#2a9d8f"))
        .replace("{{NODE_1_SHORT}}", node_1_label)
        .replace("{{NODE_2_SHORT}}", node_2_label)
        .replace("{{PAYOFF_SHORT}}", payoff_label)
        .replace("{{PHASES_JSON}}", json.dumps(phases))
    )
    temp_html = Path(output_path).with_suffix(".html")
    temp_html.write_text(html_out, encoding="utf-8")

    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(
            viewport={"width": 1920, "height": 1080},
            record_video_dir=str(Path(output_path).parent),
            record_video_size={"width": 1920, "height": 1080},
        )
        page = context.new_page()
        page.goto(f"file://{temp_html.resolve()}")
        page.wait_for_timeout(int(duration_seconds * 1000) + 1000)
        context.close()
        recorded_path = page.video.path()
        browser.close()

    final_path = Path(output_path)
    final_path.unlink(missing_ok=True)
    Path(recorded_path).rename(final_path)
    return str(final_path)