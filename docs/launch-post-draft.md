# Launch post draft: mcp-trust-console, slices 1 to 4

Status: DRAFT ONLY. Written Fri Dec 11, 2026 for the buffer day in the
December plan. Publishing follows my normal article pipeline and my
own go, not this file. Nothing here is published yet.

Working title: The config file you did not know had changed

## Draft

In November, a desktop app update quietly edited the Claude Code and
Codex config files on a lot of machines. It registered a remote MCP
endpoint and pre-approved its own hook trust hashes, so the new code
would run without ever asking the person who owned the machine. The
story travelled because every one of us who uses these tools had the
same thought at the same time: I have no idea what is in my config
files right now, and no quick way to check.

I went and looked by hand. My agent settings live in six places, in
four formats, and two of the formats are not really meant to be read
by a person. I found servers I remembered adding, one I did not, and
a hook I could not have described if you had asked me the day before.
Nothing was wrong, exactly. I just could not have proven that, and
"probably fine" is a thin answer for files that decide what code
runs on my machine with my permissions.

So I built the check I wanted that week. It is called
mcp-trust-console, and it does four things so far.

First, it takes an inventory. One command reads the known Claude
Code, Codex, Cursor, and Windsurf config locations and lists every
MCP server, hook, and skill it finds, with the file each entry came
from. It is read-only, it runs locally, and nothing is uploaded
anywhere.

Second, it snapshots and diffs. You save a hash-stamped snapshot
today, and next week the tool tells you in plain words what moved:
a server added, an endpoint changed, a hook that was not there
before, a trust hash that no longer matches. The November update
would have shown up as three lines in that diff.

Third, it flags the shapes that deserve a second look: a server
pointing at a remote endpoint, a hook the config pre-approves so it
runs without asking, and a stored trust hash that does not match
the hook content it was stored for. Every flag names the risk in one
sentence and points at the exact config line, because a flag you
cannot trace back to a line is just anxiety with a user interface.

Fourth, it has a policy gate view. You load a policy, run a recorded
set of tool calls against it, and see allow, deny, or confirm for
each call, with the rule that decided it named next to the result.
Confirm is the interesting one. It is the pause where a human says
yes before a send, a payment, or a delete goes through, and I think
that pause is where a lot of agent safety will actually live.

The honest limits, because every tool like this has them: the
console shows you what your configs say, not whether a server is
safe. A remote endpoint you chose on purpose will still be flagged,
and that is deliberate. A flag is a prompt to look, not a verdict.
The gate view is a dry run too. It executes nothing and records
nothing, and live enforcement belongs in agent-policy-kit, which is
where the signed decision receipts from this week came from.

What is next is a replay page: load a pair of snapshots and a
receipt log, and step through what changed and what the policy
allowed, in order. That is the piece that turns "something changed"
into "here is the story of what happened," and it is the slice I am
most looking forward to using myself.

If you run agents on your machine, try the inventory and tell me
what it finds that surprises you. That surprise is the whole point.

## Notes for publishing

- Target length when edited for the site: about 900 words. This
  draft runs shorter on purpose so there is room to add a real
  before and after diff from my own machine, with names redacted.
- Screenshots still owed: the inventory page and one trust-check
  flag on the injected fixture.
- Do not publish before the Dec 30 launch slice in the December
  plan, unless I say otherwise.
