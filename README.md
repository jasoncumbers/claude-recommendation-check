# recommendation-check: make Claude say what it didn't measure

When Claude recommends something, it often rests on numbers and defaults it never checked, and it can present the easy
option as the sound one. This small hook catches that before you act on it.

Every time Claude recommends something ("I recommend", "my recommendation", "my pick", "I'd go with", "I'd keep",
"I suggest", "I propose"), the reply must carry a line starting **`Not measured:`** that names each guess behind it. If it's missing, the hook sends the reply back once
and asks Claude to:

1. measure what it can right now, and list the rest on the `Not measured:` line;
2. name the more careful option, and say whether that was measured;
3. for anything touching money, private data, or something hard to undo, have a fresh reviewer agent try to break it
   first.

What you get back looks like this:

> I recommend caching the search results for 10 minutes. It cut the page load from 2.4 s to 0.3 s over 20 runs.
> The more careful option is caching per user, which I didn't build or measure.
> Not measured: whether 10 minutes is stale for your users, and memory use under real traffic.

Built by Jason Cumbers.

## Install

Requires [Claude Code](https://claude.com/claude-code) and python3. macOS and Linux.

```bash
git clone https://github.com/jasoncumbers/claude-recommendation-check.git
cd claude-recommendation-check
./install.sh
```

The installer writes only to your own Claude folder (`~/.claude`, or `$CLAUDE_CONFIG_DIR` if you set it):

```
~/.claude/skills/recommendation-check/SKILL.md
~/.claude/hooks/recommendation-check.py
one "Stop" hook entry in ~/.claude/settings.json   (your settings file is backed up first)
```

It starts working in your next Claude Code session. To check the hook itself:

```bash
python3 ~/.claude/hooks/recommendation-check.py --selftest
```

## How it behaves

- It only reads the current turn's text, so an old reply's label never excuses a new one.
- It sends a reply back **at most once** per turn, so it can't loop.
- If anything goes wrong (a missing transcript, odd input), it stays silent and lets the turn end.
- It's a word match, not a judge. A reply can say "I recommend" in passing and get sent back; adding a short
  `Not measured:` line is the fix, and it costs one line. The label only counts at the start of a line (a bullet or
  bold is fine); "was not measured" in the middle of a sentence doesn't.

To change the trigger words, edit `RECOMMENDS` at the top of `hooks/recommendation-check.py`.

## Uninstall

```bash
./uninstall.sh
```

It removes the skill, the hook file, and only its own entry in `settings.json` (backed up first).

## License

MIT. See [LICENSE](LICENSE).
