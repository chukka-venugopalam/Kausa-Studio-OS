"""
scripts/run_one_video.py

Single-process replacement for n8n specs 01-03 (idea intake through
asset prep). Runs IdeaAgent -> [pick a chain] -> VerificationAgent ->
[CLI approval gate] -> [create production] -> ScriptAgent ->
[CLI approval gate] -> VisualAgent -> append_outro, in one Python
process, no external orchestrator, no webhooks.

Deliberately does NOT auto-approve anything. Two real human gates,
both interactive CLI prompts, matching the existing schema's
'pending'/'verified' and 'researching'/'scripted' status split:
this script performs the actual DB writes for those transitions,
which today exist nowhere else in the codebase outside a removed
test-only bypass.

Does NOT touch: publishing (still blocked on OAuth, out of scope),
analytics/comment sync, error-handler retry logic. Those stay
separate, later steps.

Run: python -m scripts.run_one_video --series-name "Ocean Systems" --brand-id <uuid>
"""
import argparse
import sys

from dotenv import load_dotenv
load_dotenv()

from lib.supabase_client import get_client
from lib.video_assembly import append_outro, add_music_track, get_video_duration_s
from lib.music_composer import generate_music_bed, TEMPLATE_TO_MUSIC, STYLES as MUSIC_STYLES
from agents.idea_agent import IdeaAgent
from agents.verification_agent import VerificationAgent
from agents.script_agent import ScriptAgent
from agents.visual_agent import VisualAgent


def prompt_yes_no(question: str) -> bool:
    while True:
        answer = input(f"{question} [y/n]: ").strip().lower()
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        print("Please type y or n.")


def pick_chain_to_verify(db, brand_id: str) -> dict:
    """IdeaAgent inserts multiple candidate chains per run. Nothing in
    the existing codebase picks one automatically -- that's a real
    editorial decision, not something to guess at silently.

    Pending chains accumulate across every run (this query has no
    per-run scope), so exact repeats from earlier runs pile up
    alongside genuinely new ones. Collapse exact duplicates -- same
    hook_text + node_1 + node_2 + payoff, byte-for-byte -- keeping
    only the most recent copy of each, since 'created_at desc' means
    the first one seen per key is already the newest. This does NOT
    touch the database -- older duplicate rows still exist as
    'pending', just hidden from this one picker view."""
    pending = (
        db.table("chains")
        .select("*")
        .eq("brand_id", brand_id)
        .eq("verification_status", "pending")
        .order("created_at", desc=True)
        .execute()
    )
    if not pending.data:
        raise RuntimeError("No pending chains found after IdeaAgent ran -- check agent_runs for errors.")

    seen_keys = set()
    deduped = []
    for chain in pending.data:
        key = (chain["hook_text"], chain["node_1"], chain["node_2"], chain["payoff"])
        if key in seen_keys:
            continue
        seen_keys.add(key)
        deduped.append(chain)

    duplicate_count = len(pending.data) - len(deduped)
    if duplicate_count:
        print(f"\n({duplicate_count} exact duplicate(s) from earlier runs collapsed out of this list.)")

    print(f"\n{len(deduped)} candidate chain(s):\n")
    for i, chain in enumerate(deduped):
        print(f"[{i}] {chain['hook_text']}")
        print(f"    {chain['node_1']} -> {chain['node_2']} -> {chain['payoff']}\n")

    while True:
        raw = input(f"Pick a chain to verify+produce [0-{len(deduped)-1}]: ").strip()
        if raw.isdigit() and 0 <= int(raw) < len(deduped):
            return deduped[int(raw)]
        print("Invalid choice, try again.")


def next_episode_number(db, brand_id: str, season_number: int) -> int:
    existing = (
        db.table("productions")
        .select("episode_number")
        .eq("brand_id", brand_id)
        .eq("season_number", season_number)
        .order("episode_number", desc=True)
        .limit(1)
        .execute()
    )
    if existing.data:
        return existing.data[0]["episode_number"] + 1
    return 1


def fetch_chain_by_id(db, chain_id: str) -> dict:
    result = db.table("chains").select("*").eq("id", chain_id).execute()
    if not result.data:
        raise RuntimeError(f"No chain found with id={chain_id} -- check the id is correct and exists in this brand.")
    return result.data[0]


def main():
    parser = argparse.ArgumentParser(description="Run one full Kausa Studio OS production, single process, no n8n.")
    parser.add_argument("--brand-id", required=True, help="brands.id (uuid) to produce for")
    parser.add_argument("--series-name", default=None, help="Series name passed to IdeaAgent's prompt. Required unless --chain-id is given.")
    parser.add_argument("--series-id", default=None, help="series.id (uuid), optional")
    parser.add_argument("--chain-id", default=None,
                         help="Skip Step 1 (IdeaAgent + picker) entirely and resume from Step 2 using this existing "
                              "chains.id -- no new Gemini idea-generation call, no quota spent on Step 1.")
    parser.add_argument("--season-number", type=int, default=1)
    parser.add_argument("--template-style", default="default", help="Any key in visual_renderer.TEMPLATE_PATHS")
    parser.add_argument("--domain", default="science", help="Passed to VisualAgent for domain color tinting")
    parser.add_argument("--duration-seconds", type=float, default=40.0)
    parser.add_argument("--music-style", default=None,
                         help=f"One of {list(MUSIC_STYLES.keys())}. If omitted, auto-picked from "
                              f"--template-style via music_composer.TEMPLATE_TO_MUSIC (falls back to "
                              f"'warm_acoustic' if that template has no mapped default).")
    parser.add_argument("--no-music", action="store_true", help="Skip music generation entirely, video stays silent.")
    args = parser.parse_args()

    if not args.chain_id and not args.series_name:
        parser.error("--series-name is required unless --chain-id is given.")

    db = get_client()

    if args.chain_id:
        # --- Resume path: skip Step 1 entirely, no IdeaAgent call ---
        print(f"\n=== Skipping Step 1 -- resuming from Step 2 with existing chain {args.chain_id} ===")
        chain = fetch_chain_by_id(db, args.chain_id)
        print(f"[{chain['hook_text']}]")
        print(f"    {chain['node_1']} -> {chain['node_2']} -> {chain['payoff']}\n")
        if not prompt_yes_no("Use this chain?"):
            print("Aborted -- pass a different --chain-id.")
            sys.exit(0)
    else:
        # --- Step 1: Idea generation ---
        print("\n=== Step 1/4: Generating candidate chains ===")
        idea_agent = IdeaAgent(brand_id=args.brand_id)
        idea_agent.run(series_name=args.series_name, series_id=args.series_id)
        chain = pick_chain_to_verify(db, args.brand_id)

    chain_id = chain["id"]

    # --- Step 2: Verification (drafts sources, does NOT auto-approve) ---
    if chain.get("verification_status") == "verified":
        # Resuming via --chain-id on a chain a previous run already verified
        # -- don't call Gemini again for no reason, reuse what's already there.
        print(f"\n=== Step 2/4: Chain {chain_id} is already verified -- skipping re-verification ===")
        result = {"chain_id": chain_id, "draft_verification": chain.get("sources") or []}
    else:
        print(f"\n=== Step 2/4: Drafting verification for chain {chain_id} ===")
        claim = f"{chain['hook_text']} ({chain['node_1']} -> {chain['node_2']} -> {chain['payoff']})"
        verification_agent = VerificationAgent(brand_id=args.brand_id)
        result = verification_agent.run(chain_id=chain_id, claim=claim)

    print("\nDraft verification sources:")
    for src in result["draft_verification"]:
        if isinstance(src, dict):
            print(f"  - [{src.get('type', '?')}] {str(src.get('url_or_ref', ''))[:200]}")
        else:
            # idea_agent.py seeds chain.get("sources", []) straight from
            # Gemini's parsed JSON with no shape validation -- it can be a
            # plain string instead of {type, url_or_ref}. Don't crash on
            # data shape drift between agents, just show it as-is.
            print(f"  - {str(src)[:200]}")

    if chain.get("verification_status") == "verified":
        print("(Already verified -- skipping re-approval gate.)")
    else:
        # --- REAL HUMAN GATE 1: this is the DB write that today exists nowhere else on main ---
        if not prompt_yes_no("\nApprove this chain as verified?"):
            db.table("chains").update({"verification_status": "rejected"}).eq("id", chain_id).execute()
            print("Chain marked rejected. Stopping here -- nothing downstream will run.")
            sys.exit(0)

        approver = input("Your name/initials for verified_by: ").strip() or "unspecified"
        from datetime import datetime, timezone
        db.table("chains").update({
            "verification_status": "verified",
            "verified_at": datetime.now(timezone.utc).isoformat(),
            "verified_by": approver,
        }).eq("id", chain_id).execute()
        print("Chain marked verified.")

    # --- Create the production row (no existing agent does this) ---
    episode_number = next_episode_number(db, args.brand_id, args.season_number)
    production = db.table("productions").insert({
        "brand_id": args.brand_id,
        "chain_id": chain_id,
        "season_number": args.season_number,
        "episode_number": episode_number,
        "status": "idea",
    }).execute()
    production_id = production.data[0]["id"]
    print(f"Created production {production_id} (season {args.season_number}, episode {episode_number})")

    # --- Step 3: Script ---
    print(f"\n=== Step 3/4: Writing script for production {production_id} ===")
    chain_summary = (
        f"Hook: {chain['hook_text']}\n"
        f"Node 1: {chain['node_1']}\nNode 2: {chain['node_2']}\nPayoff: {chain['payoff']}\n"
        f"Sources: {result['draft_verification']}"
    )
    script_agent = ScriptAgent(brand_id=args.brand_id, production_id=production_id)
    script_result = script_agent.run(production_id=production_id, chain_summary=chain_summary)

    print("\n--- DRAFT SCRIPT ---")
    print(script_result["draft_script"])
    print("--- END DRAFT SCRIPT ---\n")

    # --- REAL HUMAN GATE 2: same situation as above -- no existing code path sets 'scripted' ---
    if not prompt_yes_no("Approve this script?"):
        db.table("productions").update({"status": "failed", "last_error": "script rejected at CLI gate"}).eq("id", production_id).execute()
        print("Script rejected. Stopping here.")
        sys.exit(0)

    db.table("productions").update({"status": "scripted"}).eq("id", production_id).execute()
    print("Script marked approved (status: scripted).")

    # --- Step 4: Visual + outro ---
    print(f"\n=== Step 4/5: Rendering visual (style={args.template_style}) and appending outro ===")
    visual_agent = VisualAgent(brand_id=args.brand_id, production_id=production_id)
    visual_result = visual_agent.run(
        production_id=production_id,
        domain=args.domain,
        duration_seconds=args.duration_seconds,
        output_dir="output",
        template_style=args.template_style,
    )

    main_video_path = visual_result["video_path"]  # confirmed key, see agents/visual_agent.py return

    # video_path from VisualAgent is always .webm per visual_renderer.py --
    # simple single replace, no need to chain against .mp4 too (that chain
    # was a real bug: it matched its own output and doubled the suffix,
    # producing '..._with_outro_with_outro.mp4').
    final_path = main_video_path.replace(".webm", "_with_outro.mp4")
    append_outro(main_video_path, final_path)

    # --- Step 5: Music (new -- first time this pipeline has ever produced audio) ---
    if args.no_music:
        print("\n=== Step 5/5: Skipping music (--no-music) ===")
    else:
        music_style = args.music_style or TEMPLATE_TO_MUSIC.get(args.template_style, "warm_acoustic")
        print(f"\n=== Step 5/5: Generating '{music_style}' music bed and muxing onto final video ===")
        try:
            final_duration_s = get_video_duration_s(final_path)
            music_wav_path = final_path.replace(".mp4", "_music.wav")
            generate_music_bed(music_style, duration_s=final_duration_s, output_path=music_wav_path)

            music_final_path = final_path.replace(".mp4", "_with_music.mp4")
            add_music_track(final_path, music_wav_path, music_final_path)
            final_path = music_final_path  # only swap the reported final path if this actually succeeded
            print(f"Music muxed successfully ({music_style}, {final_duration_s:.2f}s).")
        except Exception as e:
            # Fail-soft deliberately: a music bug should never destroy an
            # otherwise-good, fully-rendered silent video. Report clearly
            # and keep going with the silent version rather than crashing
            # the whole run at the very last step.
            print(f"WARNING: music generation/muxing failed, continuing with silent video. Error: {e}")

    print(f"\n=== DONE ===")
    print(f"Production: {production_id}")
    print(f"Final video: {final_path}")
    print(f"Remaining manual step (per ARCHITECTURE.md, unchanged): narration, music, "
          f"captions in Adobe Express -- see handoff doc for the exact steps.")


if __name__ == "__main__":
    main()