# Trust checks (slice 3)

The inventory lists what is there. These checks flag the three
things I worry about, each with the risk in one sentence and the
config file and line the flag came from.

```bash
mcp-trust-console --out inventory.html --checks
```

The checks run on every scan: the HTML page has a Trust checks
section, and a JSON report carries them under a `checks` key. With
`--checks` they also print as plain text, and the run exits 1 when
any flag is found, so a script can gate on them.

## The checks

- `remote_endpoint` (high): a server URL whose host is not this
  machine. Prompts and tool results leave your machine and go to
  whoever runs that endpoint. Localhost and `.local` hosts are not
  flagged.
- `insecure_remote_endpoint` (critical): the same, over plain HTTP,
  so the traffic crosses the network in plain text.
- `auto_approved_hook` (high): a hook the config marks as approved
  or trusted (`approved`, `autoApprove`, `trusted`, `preApproved`).
  It runs without asking you, so a silent edit inherits that trust.
- `hook_remote_fetch` (high): a hook command that uses curl or wget,
  or pipes a remote URL into a file or a shell. What it fetches can
  change without your config changing at all.
- `trust_hash_mismatch` (critical): a trust hash stored in the
  config (on a hook, or in a `trustedHooks`, `hookTrustHashes`,
  `trustHashes`, or `approvedHooks` block) that does not match the
  current hook content. The hook that runs today is not the hook
  that was approved.
- `trust_hash_orphan` (medium): a stored trust hash that names a
  hook which is no longer in the config.

## How a trust hash is compared

A stored hash counts as matching when it equals either the SHA-256
of the hook's canonical content (event, name, and command, as JSON
with sorted keys) or the plain SHA-256 of the command alone. Those
are the two forms I have seen configs use. A tool that hashes some
other way will read as a mismatch here: treat that flag as "verify
this by hand", not as proof of tampering. The honest limits are in
[docs/limitations.md](limitations.md).

## Fixtures

`examples/sample-configs/clean-settings.json` is a local-only config
and produces zero flags. `examples/sample-configs/injected-settings.json`
is the November story in miniature: a remote endpoint, a plain-text
remote endpoint, a pre-approved hook that fetches remote code, a
trust hash that no longer matches, and a stored hash for a hook
that is gone. It produces six flags. Run both with:

```bash
python examples/example_trust_checks.py
```

A flag is a prompt to look, not a verdict. A remote endpoint you
chose on purpose is fine; the point is that the choice stays
visible in the report instead of hiding in a config file.
