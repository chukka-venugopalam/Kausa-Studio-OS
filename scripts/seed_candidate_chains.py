"""One-off utility: inserts three real, source-backed candidate chains as
'pending' rows for manual review. Does NOT set verification_status to
'verified' -- that decision belongs to a human per the project's approval
gate. Run once, then this script can be deleted.
"""
from dotenv import load_dotenv
load_dotenv()

from lib.supabase_client import get_client, get_or_create_brand, call_with_timeout

CANDIDATE_CHAINS = [
    {
        "hook_text": "Why \"The Great Wall Is Visible From Space\" Is Completely False",
        "node_1": "In 1754, an English antiquarian casually claimed a similar wall could be \"discerned at the Moon\" -- two centuries before spaceflight existed",
        "node_2": "In 1932, Ripley's Believe It or Not turned that guess into \"fact\" for millions of readers, and it later appeared in Chinese school textbooks",
        "payoff": "Real astronauts, from Neil Armstrong to China's own Yang Liwei, confirm you can't see it -- it's only about 9 meters wide, far too narrow",
        "sources": [
            {"type": "encyclopedia", "url_or_ref": "https://www.britannica.com/question/Can-you-see-the-Great-Wall-of-China-from-space"},
            {"type": "history_article", "url_or_ref": "https://archaeology-travel.com/asia/china/great-wall-of-china/"},
        ],
        "confidence_level": "high",
    },
    {
        "hook_text": "Why Every Movie Pirate Sounds Exactly the Same",
        "node_1": "Disney cast Robert Newton, a Dorset native, as Long John Silver in 1950's Treasure Island",
        "node_2": "Newton exaggerated his own real West Country accent for the role -- rolled R's, \"arrr\" for yes",
        "payoff": "That single performance became the template for every pirate voice since; there's no real record actual pirates talked that way",
        "sources": [
            {"type": "news_history", "url_or_ref": "https://www.history.com/articles/pirate-talk-accent-origins-robert-newton"},
            {"type": "linguistics_blog", "url_or_ref": "http://dialectblog.com/2011/05/24/pirate-accent/"},
        ],
        "confidence_level": "high",
    },
    {
        "hook_text": "Bananas Are Radioactive -- Physicists Use Them as a Measuring Stick",
        "node_1": "0.012% of all potassium on Earth is the radioactive isotope potassium-40, and bananas are unusually potassium-rich",
        "node_2": "Every banana emits real, measurable radiation (~15 decays/second) -- enough that scientists coined the \"Banana Equivalent Dose\" in 1995 to teach tiny radiation exposures",
        "payoff": "Your body regulates potassium so tightly the dose resets within hours -- you'd need roughly 100 million bananas at once for it to be dangerous",
        "sources": [
            {"type": "encyclopedia", "url_or_ref": "https://en.wikipedia.org/wiki/Banana_equivalent_dose"},
            {"type": "physics_org", "url_or_ref": "https://www.versantphysics.com/2025/07/30/the-banana-equivalent-dose/"},
        ],
        "confidence_level": "high",
    },
]


def seed():
    db = get_client()
    brand_id = get_or_create_brand(db)

    inserted = []
    for chain in CANDIDATE_CHAINS:
        payload = {**chain, "brand_id": brand_id}
        result = call_with_timeout(
            lambda p=payload: db.table("chains").insert(p).execute(),
            timeout_seconds=15.0,
            max_retries=3,
        )
        inserted.append(result.data[0]["id"])
        print(f"Inserted (pending): {chain['hook_text']!r} -> {result.data[0]['id']}")

    return inserted


if __name__ == "__main__":
    seed()