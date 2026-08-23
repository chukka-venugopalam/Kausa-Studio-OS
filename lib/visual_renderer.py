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
    return "".join(f'<tspan x="{x}" dy="{0 if i == 0 else line_height}">{l}</tspan>' for i, l in enumerate(lines))


def _parse_script_sections(script_text):
    parts = re.split(r'\*\*(.+?)\*\*', script_text)
    sections = []
    for i in range(1, len(parts), 2):
        label = parts[i].strip()
        text = parts[i + 1].strip() if i + 1 < len(parts) else ""
        if text:
            sections.append((label, text))
    return sections


def _compute_phase_durations_ms(sections, total_duration_s, min_duration_s=3.0):
    word_counts = [len(text.split()) for _, text in sections]
    total_words = sum(word_counts) or 1
    raw = [max(min_duration_s, (wc / total_words) * total_duration_s) for wc in word_counts]
    scale = total_duration_s / sum(raw)
    return [round(d * scale * 1000) for d in raw]


def render_thread_animation(chain, script_text, output_path, domain="science", duration_seconds=40.0):
    sections = _parse_script_sections(script_text)
    if not sections:
        sections = [("Payoff", chain.get("payoff", ""))]
    durations_ms = _compute_phase_durations_ms(sections, duration_seconds)
    phases = [{"label": l, "text": t, "duration_ms": d} for (l, t), d in zip(sections, durations_ms)]

    template = TEMPLATE_PATH.read_text()
    html = (
        template.replace("#2a9d8f", DOMAIN_COLORS.get(domain, "#2a9d8f"))
        .replace("{{NODE_1_SHORT}}", _wrap_svg_text(chain["node_1"], x=200))
        .replace("{{NODE_2_SHORT}}", _wrap_svg_text(chain["node_2"], x=960))
        .replace("{{PAYOFF_SHORT}}", _wrap_svg_text(chain["payoff"], x=1720))
        .replace("{{PHASES_JSON}}", json.dumps(phases))
    )
    temp_html = Path(output_path).with_suffix(".html")
    temp_html.write_text(html, encoding="utf-8")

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