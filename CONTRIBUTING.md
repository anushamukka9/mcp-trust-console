# Contributing

Thanks for looking. Issues and pull requests are welcome.

Ground rules for this repo:

- Read-only is the product. A change that writes to a config
  location or makes a network call does not belong here.
- Plain hyphens only. No em-dashes anywhere, in code, docs, or
  commit messages.
- Tests and ruff must pass on Python 3.10, 3.11, and 3.12.
- If you add a config location or shape, add a fixture and a test
  in the same change.
