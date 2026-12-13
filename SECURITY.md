# Security policy

## Supported versions

Pre-1.0. Only the latest revision of `main` receives fixes; there is no
back-porting.

## Reporting a vulnerability

Report privately through GitHub Security Advisories: use "Report a
vulnerability" under the Security tab at
[github.com/butshouldwe/hermes-paperinstruments/security/advisories/new](https://github.com/butshouldwe/hermes-paperinstruments/security/advisories/new).
Do not open a public issue for a suspected vulnerability.

## Response timeline

All timelines start when we receive the report.

- We will acknowledge the report within 7 days.
- For high and critical reports, we will provide a fix or mitigation plan
  within 30 days.
- We will coordinate public disclosure with the reporter within 90 days.

## Scope

Advisory scope covers this plugin: `plugin.yaml`, `__init__.py`, the tests and
scripts, and the CI workflows under `.github/workflows/`.

In scope: anything a user is exposed to by installing the plugin, and anything
that could weaken the repository's gates.

Out of scope: the Paper Instruments API service itself (report to Paper
Instruments), and Hermes Agent core (report to
[NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent)).
