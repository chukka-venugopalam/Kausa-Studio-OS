"""Runs CommentMiningAgent for real: real Supabase, real Gemini.
Comments are hand-written stand-ins for real YouTube/Instagram
comments -- there's no published episode yet to pull real ones from.
"""
from dotenv import load_dotenv
load_dotenv()

from lib.supabase_client import get_client, get_or_create_brand
from agents.comment_mining_agent import CommentMiningAgent

db = get_client()
brand_id = get_or_create_brand(db)
print("Using brand:", brand_id)

sample_comments = [
    {"author": "curious_viewer_22", "text": "love this! did you know old glass windows are thicker at the bottom because glass slowly flows over centuries? would be cool if that were actually true lol"},
    {"author": "mel_b", "text": "great video, subscribed!"},
    {"author": "dan_the_engineer", "text": "you should do one on why manhole covers are round, not square -- it's not just tradition, there's a real geometric reason they can't fall through their own hole"},
]

agent = CommentMiningAgent(brand_id=brand_id)
result = agent.run(comments=sample_comments)
print("Agent result:", result)
