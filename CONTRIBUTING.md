# Contributing

Thanks for wanting to improve the Paper Instruments provider plugin. Everyone
who takes part agrees to the [code of conduct](CODE_OF_CONDUCT.md). Two rules
up front:

1. **The gates are the contract.** `ci / verify` (the unit tests plus the
   mutant control) and `ci / validate` (`hermes plugins validate`) run in CI on
   every pull request. Keep every gate green; a red gate is not a discussion.
   Skipped tests fail CI on purpose.
2. **Every encoded rule needs a test and a mutant.** The plugin exists to encode
   the rules Paper Instruments documents for Ultramarine. A rule without a
   test, or a test that survives its removal in `scripts/mutant_control.py`,
   does not guard anything.

## Bugs, requests and questions

Open an issue with the matching form. Report security problems privately, as
[SECURITY.md](SECURITY.md) describes.

## Proposing a change

1. Fork the repository, branch from `main`, and keep each pull request to one
   concern.
2. Describe what changed, why, and how you verified it. Commands with observed
   output beat prose.
3. Run the checks locally before you open the pull request:

   ```bash
   HERMES_AGENT_ROOT=/path/to/hermes-agent python3 -m unittest discover -s tests
   HERMES_AGENT_ROOT=/path/to/hermes-agent python3 scripts/mutant_control.py
   hermes plugins validate .
   ```

   CI re-runs what you proved; it does not discover it.
4. Disclose AI assistance in the pull request template. You own the change
   either way.

## Licence

Contributions are accepted under the repository's licence (MIT), inbound
equal to outbound. There is no CLA and no DCO.
