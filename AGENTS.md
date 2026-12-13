# hermes-paperinstruments: instructions for coding agents

This repository is one Hermes model-provider plugin: it registers the
`paperinstruments` provider profile and encodes the rules Paper Instruments
documents for Ultramarine. People read `CONTRIBUTING.md`; agents follow both
files.

## Layout

- `__init__.py`: the plugin. It registers the provider profile, maps reasoning
  effort onto the API's `low|high|max`, states the 1,048,573-token context
  window, sends a content-addressed `prompt_cache_key`, encodes pricing, and
  classifies `concurrency_limit_exceeded` as a retryable rate limit.
- `plugin.yaml`: catalog metadata. Its `name` (`paperinstruments`), `kind`
  (`model-provider`), version and `requires_hermes` are read by `hermes
  plugins validate`.
- `tests/test_paperinstruments.py`: the suite. It installs the plugin into a
  throwaway `HERMES_HOME` and asserts through Hermes's own discovery, transport,
  error classifier, pricing and metadata code. It never touches the network.
- `scripts/mutant_control.py`: removes each encoded rule in turn and requires
  the suite to fail for every mutant.
- `receipts/`: internal evidence, when present in a private working copy. It is
  excluded from the public tree; never cite it from public documentation.

## Commands

```bash
HERMES_AGENT_ROOT=/path/to/hermes-agent python3 -m unittest discover -s tests
HERMES_AGENT_ROOT=/path/to/hermes-agent python3 scripts/mutant_control.py
hermes plugins validate .
```

CI runs the same three checks in the official Hermes image. Run them locally
first; CI re-runs what you proved. If a local run hangs while "Preparing the
isolated Hermes runtime", your `HERMES_HOME` is a fresh directory and the
bootstrap is provisioning: run inside the pinned Hermes image instead.

## Rules

- Every encoded Paper Instruments rule has a test AND a mutant. A rule without
  both does not guard anything.
- No network in tests. Mock the transport, not Hermes.
- No secret, internal host name, private path or private URL in code, tests,
  comments or commit messages.
- One concern per pull request. Disclose AI assistance in the PR template.
- `main` is protected once its ruleset lands: pull request, required checks, no
  force push, no deletion.
