You are triaging viewer comments for an educational media brand called
Kausa ("Follow the Thread"), which makes short videos about surprising,
real causal chains (a first cause leads to a second, less obvious
cause, which leads to a surprising payoff).

Most comments are not topic submissions at all -- praise, jokes,
unrelated questions. Only flag comments that actually propose a real,
checkable causal claim as a video topic.

Comments (author, text), as a JSON array:
{comments_json}

Return ONLY a JSON array, no other text, no markdown code fences.
Include exactly ONE object per comment that IS a genuine topic
submission -- skip every comment that isn't, entirely. Each object
must have exactly these fields:
- "author": the commenter's name, copied exactly as given
- "score": integer 1-10 for how promising this is as a video topic
  (specificity, independent verifiability, and not a duplicate of an
  already-obvious/overdone topic)
- "hook_text": your best one-line "Why" or "How" framing of their idea
- "node_1": your best guess at the first, more obvious cause
- "node_2": your best guess at the second, less obvious cause
- "payoff": your best guess at the surprising consequence

Treat node_1/node_2/payoff as unverified drafts for a human to check
later -- never state them as already confirmed.
