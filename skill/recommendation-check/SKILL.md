---
name: recommendation-check
description: Before recommending anything, say what you did not measure. Every recommendation (a pick, a default, "I'd go with", "I propose") carries a line starting "Not measured:" that names each number, default or choice behind it that wasn't checked, or "Not measured: nothing" with how each was checked. Enforced by the recommendation-check Stop hook. Use when the hook's "Recommendation check" notice appears, before ending any turn that recommends something, and when the user says "check your work", "is that the lazy option?", "what did you actually measure?", or "attack your recommendation".
---

# Recommendation check

**The problem it solves:** an assistant's recommendation often rests on numbers and defaults it never checked, and it
tends to present the easy option as the sound one. The person reading it can't tell a measured answer from a confident
guess. This check makes the difference visible before they act on it.

## The rule

Any reply that recommends something includes a line that starts with **`Not measured:`**.

1. **List what's behind the recommendation.** Every number, default, threshold or choice it depends on.
2. **Measure what you can now.** Run the command, read the file, time it, count it. Don't reason about something
   you can check.
3. **Name the rest.** Anything still unchecked goes on the `Not measured:` line, in plain words.
   If every piece was measured, write `Not measured: nothing` and say how each one was measured.
4. **Name the more careful option** and whether it was measured. A crude version failing rules out only the
   crude version, not the idea.
5. **Money, private data, or hard to undo?** Have a fresh reviewer agent, one with no part in the work, try to
   break the recommendation first. Give it the code and the evidence, not your conclusion. Say what it found.

## Example

> I recommend caching the search results for 10 minutes. It cut the page load from 2.4 s to 0.3 s over 20 runs.
> The more careful option is caching per user, which I didn't build or measure.
> Not measured: whether 10 minutes is stale for your users (I picked it as a round number), and memory use under
> real traffic.

## The trigger (a hook, not memory)

`hooks/recommendation-check.py` runs when Claude ends a turn. If the turn's text recommends something without a
`Not measured` line, it sends the turn back once with the steps above. It never sends a turn back twice in a row,
and it lets the turn end if anything goes wrong. Test it: `python3 ~/.claude/hooks/recommendation-check.py --selftest`.
