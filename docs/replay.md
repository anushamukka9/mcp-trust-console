# Incident replay

Slices 1 to 4 answer one question each. When something has gone
wrong, or looks like it might have, I want the whole story in one
order: what the machine looked like before, what the policy
allowed while things were happening, and what the machine looks
like now. That is the replay page.

## Run it

```bash
mcp-trust-console --replay \
  --before examples/replay/before.json \
  --after examples/replay/after.json \
  --receipts examples/replay/receipts.jsonl \
  --receipt-key demo-replay-key-not-a-real-secret-0123456789 \
  --out replay.html
open replay.html
```

The page steps through the timeline one step at a time, with
Previous, Next, and Show all steps buttons. The same timeline is
printed as plain text, and `--format json --out replay.json`
writes it as data instead of a page. The bundled example runs
the same files and checks the counts:

```bash
python examples/example_replay.py
```

## What goes in

- Two snapshots in the slice 2 format. The diff between them is
  computed here, so the pair is the whole config story.
- A decision receipt log: JSONL, a JSON list, or an object with a
  `receipts` list. The signed kind is the agent-policy-kit
  receipt (policy, rule, decision, reason, action, issued_at,
  receipt_id, and an HMAC-SHA256 signature). Plain unsigned
  entries with a decision, a rule, an action, and a time are
  accepted too, and are labelled unsigned in the timeline.

## How the order works

The before snapshot comes first, at its recorded time. Receipts
follow in the order they were issued. Config changes come next,
placed just before the after snapshot: a diff proves a change
happened between the two snapshots, not the minute it happened,
so the replay does not invent a time for it. The after snapshot
closes the timeline.

In the bundled story, the receipts show a search allowed, a
small refund paused for a human, and a user delete denied. The
diff then shows the remote docs endpoint moved and a new Stop
hook added. Seeing the denied delete and the new hook in one
timeline is the point: each file on its own looked smaller.

## Verification, stated plainly

Pass `--receipt-key` and every signed receipt is verified: the
HMAC is rebuilt over the canonical payload from agent-policy-kit's
receipt format, and the receipt id is rebuilt from that payload.
A changed receipt, or the wrong key, marks that step failed and
the command exits 1. Without a key, a signed receipt is shown as
unverified, never as verified. Unsigned entries are shown as
unsigned. HMAC is symmetric, so anyone holding the key can also
mint receipts; this proves a receipt has not changed since it
was signed, not that the action ran as described.

Exit codes: 0 when the replay builds and no verified receipt
failed, 1 when a receipt fails verification, 2 when an input
file is missing or malformed.
