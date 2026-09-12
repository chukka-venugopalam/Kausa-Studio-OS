# Kausa Studio OS

An AI-assisted production pipeline for **Kausa**, a faceless educational
short-form video series ("Follow the Thread") that turns surprising,
fact-checked causal chains — in science, history, and culture — into
short animated videos with generated background music.

Built solo. Designed so a stranger can clone this, read this file, and
actually run it end to end.

Read **ARCHITECTURE.md** for the underlying design philosophy and the
full agent roster. This file is setup, usage, and "how do I change X."

---

## What this actually does today

Given a topic, this pipeline:

1. **Generates candidate causal chains** — "Why/how [everyday thing] →
   [surprising cause] → [bigger consequence]" — via Gemini.
2. **Drafts a fact-check** for a chain you pick: named sources, a
   verification writeup, and a live Wikipedia cross-check. **A human
   approves or rejects every chain before it becomes canon** — this
   is a permanent, deliberate gate, not a placeholder (see
   ARCHITECTURE.md §3 for why).
3. **Writes an episode script** in a fixed beat structure (Cold Open →
   Curiosity → Node 1 → Node 2 → Payoff → Bridge → CTA), again with a
   human approval gate before it's used.
4. **Renders the core visual** — a three-node animated "thread"
   diagram — fully automatically via Playwright (headless Chromium),
   in any of 10 distinct visual styles (see below).
5. **Appends a branded outro**, with a smooth fade instead of a hard
   cut, via ffmpeg.
6. **Generates a matching instrumental music bed** (also via code, no
   external audio library, no sample packs — pure synthesis) and muxes
   it onto the final video.

What it does **not** yet do: add narration or captions (still a manual
step, see ARCHITECTURE.md), or publish anywhere (YouTube/Instagram
upload requires OAuth setup that hasn't been built — see "Known gaps"
below).

---

## Quick start

```bash
git clone https://github.com/chukka-venugopalam/Kausa-Studio-OS.git
cd Kausa-Studio-OS
python -m venv .venv
# Windows:
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
python -m playwright install chromium

cp .env.example .env
# fill in real SUPABASE_URL, SUPABASE_KEY, GEMINI_API_KEY
```

Set up the database: create a free Supabase project, paste
`supabase/schema.sql` into its SQL editor, run it.

Then run one full production, start to finish, in a single command —
no external orchestrator required:

```bash
python -m scripts.run_one_video --brand-id <your-brand-uuid> --series-name "Ocean Systems"
```

This will: generate chains, let you pick one, show you the draft
verification, ask you to approve it, show you the draft script, ask
you to approve it, then render the video, append the outro, and mux
in music — printing the final file path when done.

**Already have a chain you like and just want to re-render it** (a
different visual style, testing music, etc.) without spending a new
Gemini call on idea generation:

```bash
python -m scripts.run_one_video --brand-id <uuid> --chain-id <chains.id uuid> --template-style neonnoir
```

Find a `chain-id` via Supabase's SQL editor:
`select id, hook_text, verification_status from chains order by created_at desc;`

---

## Visual styles

10 complete, tested visual templates live in `assets/thread_animation_*.html`,
selectable via `--template-style`:

| Style | Feel | Good fit for |
|---|---|---|
| `default` | Navy/gold | General |
| `ledger` | Navy/gold, formal | Formal/academic topics |
| `field_notes` | Near-black, teal | Naturalist/exploratory |
| `glass_ledger` | Navy/gold, sans-serif | Modern/clean |
| `field_guide` | Cream paper, forest green | Nature, biology, ecology |
| `chalkboard` | Matte black, chalk texture | Physics, math, mechanisms |
| `blueprint` | Blueprint blue, drafting-style | Engineering, systems |
| `neonnoir` | Near-black, magenta/cyan glow | Pop-science, viral topics |
| `observatory` | Deep space, starlight | Space, astronomy, deep time |
| `watercolor` | Ivory, sepia/teal wash | History, culture, human stories |

Nothing forces one style per channel — pick per-episode based on
content. `--template-style` accepts any key from
`lib/visual_renderer.py`'s `TEMPLATE_PATHS` dict; adding an 11th style
means adding one new HTML file plus one new dict entry (see "Adding a
new visual style" below).

---

## Music styles

Generated in-process by `lib/audio_synth.py` (pure-numpy waveform
synthesis: sine/square/saw/triangle oscillators, ADSR envelopes,
simple filtering — no audio-device dependency anywhere, so this runs
identically on a laptop or a headless CI runner) and composed into
short instrumental beds by `lib/music_composer.py`:

| Style | Feel | Auto-picked for |
|---|---|---|
| `warm_acoustic` | Sparse, unhurried, triangle-wave pad | `field_guide`, `watercolor` |
| `playful_light` | Plucky arpeggio + soft kick | `chalkboard` |
| `minimal_pulse` | Precise single-note synth pulse | `blueprint` |
| `synth_drive` | Driving synthwave bassline | `neonnoir` |
| `ambient_swell` | Slow-swelling ambient pad | `observatory` |

`run_one_video.py` auto-picks a music style matching your visual
style via `music_composer.TEMPLATE_TO_MUSIC`; override with
`--music-style <name>`, or skip music entirely with `--no-music`.

Music generation is deliberately **fail-soft**: if it errors for any
reason, the pipeline logs a warning and keeps the otherwise-complete
silent video rather than losing a good render over a music bug.

---

## Orchestration: one script, no n8n required

Everything above runs as a single Python process
(`scripts/run_one_video.py`) — no external workflow tool, no webhooks,
no separate service to keep running.

**An n8n-based alternative exists and is documented** in
`n8n-workflows/specs/*.md`, for anyone who prefers a visual workflow
tool, wants human-approval gates as inspectable nodes rather than CLI
prompts, or is scheduling this to run unattended on a timer. Both
paths call the same underlying agents in `agents/`; neither is more
"correct" than the other. If you only want the simplest path, ignore
that folder entirely and use `run_one_video.py`.

The GitHub Actions workflow (`.github/workflows/agent-daily-pipeline.yml`)
is the dispatcher the n8n path talks to; it's independent of
`run_one_video.py` and not required if you're only using the single-script
path locally.

---

## Repo structure

```
agents/              9 Python agents, all subclassing BaseAgent
lib/                 Shared logic: Supabase client, Gemini client,
                     visual rendering, audio synthesis, video assembly
assets/              10 visual templates, outro clip, thumbnail template
prompts/             Gemini prompt templates (idea gen, scripts, etc.)
scripts/             CLI entry points, incl. run_one_video.py and
                     per-agent smoke tests
supabase/schema.sql  Full database schema
n8n-workflows/specs/ Documented alternative orchestration path
.github/workflows/   CI + the GitHub-Actions dispatch target for n8n
tests/               Unit tests (BaseAgent retry/logging logic)
```

---

## Adding a new visual style

1. Copy an existing template in `assets/` closest to the look you
   want as a starting point (all of them share the same camera/phase
   JS engine — copy that part exactly, only change CSS + SVG markup).
2. Add one entry to `TEMPLATE_PATHS` in `lib/visual_renderer.py`.
3. (Optional) Add a matching entry to `TEMPLATE_TO_MUSIC` in
   `lib/music_composer.py` if you want a specific music style to
   auto-pick with it.
4. Test it standalone before relying on it in a real run — substitute
   real sample data for `{{NODE_1_SHORT}}` / `{{NODE_2_SHORT}}` /
   `{{PAYOFF_SHORT}}` / `{{PHASES_JSON}}` and open the result directly
   in a browser, or render it through
   `lib/visual_renderer.render_thread_animation()` directly with
   Playwright to catch any JS errors before a full pipeline run.

## Adding a new music style

Add a new function to `lib/music_composer.py` following the shape of
the existing five (`warm_acoustic`, `playful_light`, etc.) — each
takes `duration_s`, returns a normalized `np.ndarray` built from
`lib/audio_synth.py`'s primitives (`sine_wave`, `saw_wave`,
`adsr_envelope`, `mix`, `concat_with_crossfade`, etc.). Register it in
the `STYLES` dict at the bottom of the file.

---

## Known gaps (contributions welcome)

- **Publishing is not implemented.** `agents/publishing_agent.py`
  raises `NotImplementedError` — YouTube (OAuth2) and Instagram (Meta
  Graph API, business account + long-lived token) upload flows need
  to be built.
- **Narration and captions are still a manual step**, done by hand in
  Adobe Express (or any editor) after this pipeline's output — see
  ARCHITECTURE.md for the exact manual steps currently used.
- **Script structure is currently fixed** — every episode follows the
  identical seven-beat shape with the same opening rule ("open with
  the surprising node, never the obvious one"). Worth varying per
  episode; see `prompts/script_writing.md`.
- Analytics/comment-mining agents are built to receive real platform
  data (`platform_metrics`, `comments`) but nothing yet supplies that
  data, since it depends on the publishing agent existing first.

---

## Contributing

Standard fork-and-PR. A few things worth knowing before you touch the
code:

- All 9 agents subclass `BaseAgent` (`agents/base_agent.py`) and
  override `execute()`, never `run()` — `run()` handles logging/retry
  bookkeeping uniformly across every agent.
- The verification and script-approval human gates in
  `run_one_video.py` are intentional, not a missing feature — see
  ARCHITECTURE.md §1 for why "nothing is invented" is a permanent
  design constraint, not a launch-day placeholder.
- Every visual template shares identical phase/camera JavaScript by
  design (only CSS/SVG differ) — if you find yourself editing that JS
  in just one template, you're probably about to introduce visual
  inconsistency; consider whether the change belongs in all of them.