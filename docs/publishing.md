# Publishing

Releases use PyPI trusted publishing (OIDC), so no token is stored.
One-time setup: on PyPI and TestPyPI, add a pending publisher for
project `mcp-trust-console`, owner `anushamukka9`, repo
`mcp-trust-console`, workflow `publish.yml`, environment `pypi`
(PyPI) and `testpypi` (TestPyPI). Manual workflow runs publish to
TestPyPI only. A published GitHub Release publishes to PyPI.
Version bump spots: `pyproject.toml` and
`src/mcp_trust_console/__init__.py` (a test keeps them in sync).
