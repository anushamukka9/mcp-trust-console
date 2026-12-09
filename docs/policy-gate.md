# Policy gate view

Slice 4 connects the console to agent-policy-kit, the policy-as-code
repo in this suite. You load a policy, load a recorded set of tool
calls, and see what the policy would say about each call before any
of them run: allow, deny, or confirm, with the deciding rule named.

Confirm is the pause. The call does not run until a human who is
right there says yes, in the style of MCP elicitation. It is not a
soft allow and it is not a deny. A policy written for
agent-policy-kit may say approve instead of confirm; the console
reads that as confirm, because the console shows the pause, it does
not run the approval workflow itself.

## Run it

```bash
mcp-trust-console --gate \
  --policy examples/policy-gate/policy.json \
  --calls examples/policy-gate/tool-calls.json
```

Or from Python:

```bash
python examples/example_policy_gate.py
```

The bundled demo runs 8 recorded calls against a small support
policy: 2 allow, 2 confirm, 4 deny, and every call carries an
expectation that the demo checks. The command exits 0 when every
expectation holds, 1 when an expectation moves (a denied call that
was expected to be denied is a pass), and 2 when the policy or the
call file cannot be read. With the
normal HTML or JSON output, the gate results ride along: a Policy
gate table in the page, and a gate key in the JSON report.

## Policy format

The format mirrors agent-policy-kit so a policy written there runs
here without translation. JSON is the built-in format; YAML loads
when PyYAML is present, which agent-policy-kit brings with it.

```json
{
  "name": "console-demo-policy",
  "default": "deny",
  "rules": [
    {
      "name": "small-refund-pauses",
      "decision": "confirm",
      "description": "Refunds up to 200 pause for a human.",
      "match": {"tool": "refund.issue", "args.amount": {"lte": 200}}
    }
  ]
}
```

Rules are checked in order and the first match wins. Match keys are
agent, tool, and resource (glob patterns, with {agent} style
placeholders), plus args fields with plain values or operator
objects: eq, ne, gt, gte, lt, lte, in, not_in, exists, regex, glob,
and contains. An any_of list holds groups that are ORed.

## Call format

A JSON list, a calls or scenarios object, or JSONL. Each entry is a
wrapped call with a name, an action, and an optional expect, or a
bare action with a tool field. Expectations turn the run into a
regression check for the policy: edit a rule, run the gate again,
and any call whose decision moved is named as a mismatch.

## What it does not do

It does not execute a call, open a network connection, or write an
approval record. It does not time-window rules in this slice, and it
does not compose several policies the way agent-policy-kit's policy
sets do. For live enforcement and approval workflows, use
agent-policy-kit itself. This view is for looking before you run.
