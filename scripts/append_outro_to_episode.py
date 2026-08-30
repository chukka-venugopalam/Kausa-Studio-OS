"""Appends the brand outro to a rendered episode's silent visual,
producing one combined file ready to bring into Adobe Express for
narration, captions, and music.

Usage:
    python -m scripts.append_outro_to_episode output/<production_id>_thread.webm
"""
import sys
from pathlib import Path

from lib.video_assembly import append_outro

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python -m scripts.append_outro_to_episode <path_to_rendered_visual.webm>")
        sys.exit(1)

    main_video = sys.argv[1]
    output_path = str(Path(main_video).with_name(Path(main_video).stem + "_with_outro.mp4"))

    result = append_outro(main_video, output_path)
    print(f"Combined video (visual + outro) saved to: {result}")
    print("Next: bring this into Adobe Express for narration, captions, and music.")