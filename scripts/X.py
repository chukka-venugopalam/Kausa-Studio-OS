# Quick diagnostic: what's the MIN_SCORE_TO_INSERT in the actual file?
# And did the agent really skip the insert, or did something else fail silently?
from dotenv import load_dotenv
load_dotenv()
from lib.supabase_client import get_client, get_or_create_brand

db = get_client()
brand_id = get_or_create_brand(db)

# Check if any chains were actually inserted from comment-mining today
recent_chains = (db.table("chains")
                .select("id,hook_text,credited_suggester,created_at")
                .eq("brand_id", brand_id)
                .order("created_at", desc=True)
                .limit(10)
                .execute())
print("recent chains:")
for row in recent_chains.data:
    print(f"  {row['created_at']}: {row['hook_text'][:50]!r} | credited: {row['credited_suggester']}")

# Check contributors table
contribs = (db.table("contributors")
           .select("platform_username,credited_chain_count")
           .eq("brand_id", brand_id)
           .execute())
print("\ncontributors:")
for row in contribs.data:
    print(f"  {row['platform_username']}: {row['credited_chain_count']} chains")