#!/usr/bin/env python3
# installed-from: claude-recommendation-check (https://github.com/jasoncumbers/claude-recommendation-check)
"""Recommendation check: a Claude Code Stop hook.

When Claude's reply recommends something ("I recommend", "my recommendation", "my pick", "I'd go with", "I'd keep",
"I suggest", "I propose"...) but carries no line starting "Not measured:", the hook sends the reply back once, asking Claude to:
  1. name every number, default or choice behind the recommendation that it set without measuring,
     measure what it can now, and list the rest on a line starting "Not measured:";
  2. name the more careful option and say whether that was measured;
  3. for anything touching money, private data or something hard to undo, have a fresh reviewer agent
     try to break it first.

Why: an assistant's recommendation often rests on defaults and guesses it never checked, and it tends to propose the
easy option as if it were the sound one. Making the unmeasured parts visible is cheap; acting on a confident guess is not.

It never sends a reply back twice in a row (stop_hook_active), reads only the tail of the session transcript, and lets
the turn end if anything goes wrong. Test it with:  python3 recommendation-check.py --selftest
"""
import json
import os
import re
import sys

# Words that steer the reader toward a choice.
# "recommendation-check" (this hook's own name) doesn't count.
RECOMMENDS = re.compile(
    r"\b(recommend(?:s|ed|ing|ation|ations)?(?![\w-])|my pick|my recommendation|"
    r"i'?d (?:keep|go with|pick|choose|stick with)|i would (?:keep|go with|pick|choose|stick with)|"
    r"i suggest|i propose)\b",
    re.IGNORECASE,
)
# The label the reply must carry: a line that starts with "Not measured:" (bullets and bold allowed).
LABELED = re.compile(r"^\W{0,6}not measured\W{0,4}:", re.IGNORECASE | re.MULTILINE)

REASON = (
    "Recommendation check: this message recommends something but has no 'Not measured:' line. Before sending it:\n"
    "1. List every number, default or choice behind the recommendation that you set without measuring. Measure each "
    "one you can now; put the rest in a line that starts 'Not measured:'. If every one is measured, write "
    "'Not measured: nothing' and say how each was measured.\n"
    "2. Name the more careful option and whether it was measured. A crude version failing rules out only the crude "
    "version.\n"
    "3. If the recommendation touches money, private data, or something hard to undo, have a fresh reviewer agent "
    "with no part in the work try to break it first (give it the code and the evidence, not your conclusion), and "
    "say what it found.\n"
    "Then rewrite the message."
)

TAIL_BYTES = 600_000


def is_prompt(entry):
    """What starts a turn: a message the user typed, or a notice Claude answers; not a tool result or injected text."""
    if entry.get("isMeta"):
        return False
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, str):
        return True
    if not isinstance(content, list):
        return False
    kinds = {b.get("type") for b in content if isinstance(b, dict)}
    return bool(kinds) and "tool_result" not in kinds   # text, an image, or both


def turn_text(path):
    """Everything the assistant wrote this turn (its text since the last prompt). The user sees all of it."""
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - TAIL_BYTES))
            tail = f.read().decode("utf-8", "replace")
    except OSError:
        return ""
    lines = tail.split("\n")
    if size > TAIL_BYTES:
        lines = lines[1:]  # the first line may be cut
    out = []
    for line in reversed(lines):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        kind = entry.get("type")
        if kind == "user":
            if is_prompt(entry):
                break
            continue  # a tool result: the turn goes on before it
        if kind != "assistant":
            continue
        content = (entry.get("message") or {}).get("content") or []
        if isinstance(content, str):
            out.append(content)
            continue
        text = "\n".join(b.get("text") or "" for b in content if isinstance(b, dict) and b.get("type") == "text")
        if text:
            out.append(text)
    return "\n".join(reversed(out))


def decide(data, text):
    """The block reason, or None to let the turn end."""
    if data.get("stop_hook_active"):
        return None  # already sent back once this turn
    text = (text or "").replace("\u2019", "'").replace("\u2018", "'")   # curly apostrophes count too
    if not text or not RECOMMENDS.search(text) or LABELED.search(text):
        return None
    return REASON


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    # The transcript file can lag the live chat, so the final reply Claude Code hands us is always judged too.
    text = "\n".join(t for t in (turn_text(data.get("transcript_path") or ""), data.get("last_assistant_message") or "") if t)
    reason = decide(data, text)
    if reason:
        print(json.dumps({"decision": "block", "reason": reason}))
    return 0


def selftest():
    import tempfile
    results = []

    def check(name, cond):
        results.append(cond)
        print(("PASS " if cond else "FAIL ") + name)

    check("recommendation without label is sent back", decide({}, "I recommend option B.") is not None)
    check("'my pick' is caught", decide({}, "My pick is the cheaper plan.") is not None)
    check("'I'd go with' is caught", decide({}, "I'd go with Postgres here.") is not None)
    check("labeled recommendation passes", decide({}, "I recommend B.\nNot measured: the cache size.") is None)
    check("'Not measured: nothing' passes", decide({}, "I recommend B.\nNot measured: nothing (timed both).") is None)
    check("a bulleted, bold label passes", decide({}, "I recommend B.\n- **Not measured:** load.") is None)
    check("'not measured' mid-sentence doesn't count", decide({}, "I recommend B. Latency was not measured.") is not None)
    check("the hook's own name doesn't trigger", decide({}, "I installed the recommendation-check hook.") is None)
    check("'proposal' alone doesn't trigger", decide({}, "Here is the proposal document you asked for.") is None)
    check("'recommendations' triggers", decide({}, "My recommendations: ship A.") is not None)
    check("a curly apostrophe still triggers", decide({}, "I\u2019d go with plan A.") is not None)
    check("no recommendation passes", decide({}, "Done. The tests pass.") is None)
    check("second stop in a turn passes", decide({"stop_hook_active": True}, "I recommend B.") is None)
    check("empty text passes", decide({}, "") is None)
    with tempfile.TemporaryDirectory() as td:
        tp = os.path.join(td, "t.jsonl")
        rows = [{"type": "user", "message": {"content": "earlier"}},
                {"type": "assistant", "message": {"content": [{"type": "text", "text": "Not measured: old turn"}]}},
                {"type": "user", "message": {"content": [{"type": "image", "source": {}}]}},
                {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash"}]}},
                {"type": "user", "message": {"content": [{"type": "tool_result", "content": "x"}]}},
                {"type": "assistant", "message": {"content": [{"type": "text", "text": "I recommend A."}]}}]
        with open(tp, "w") as f:
            f.write("\n".join(json.dumps(r) for r in rows) + "\n")
        t = turn_text(tp)
        check("reads this turn only (an image-only message starts a turn)", "I recommend A." in t and "old turn" not in t)
        check("an old turn's label doesn't excuse this one", decide({}, t) is not None)
        check("missing transcript reads as empty", turn_text(os.path.join(td, "nope.jsonl")) == "")
    print(f"\n{sum(results)}/{len(results)} passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        sys.exit(selftest())
    try:
        sys.exit(main())
    except Exception:  # never break a session over the check itself
        sys.exit(0)
