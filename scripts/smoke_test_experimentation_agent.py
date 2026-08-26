"""Runs ExperimentationAgent for real: real Supabase, real Gemini."""
from dotenv import load_dotenv
load_dotenv()

from lib.supabase_client import get_client, get_or_create_brand
from agents.experimentation_agent import ExperimentationAgent

db = get_client()
brand_id = get_or_create_brand(db)
print("Using brand:", brand_id)

agent = ExperimentationAgent(brand_id=brand_id)
result = agent.run()
print("Agent result:", result)
