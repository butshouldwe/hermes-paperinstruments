# Changelog

All notable changes to this plugin are recorded here. Versions follow
`plugin.yaml`; each release has a `v<version>` git tag and a GitHub release.

## 0.1.0 - 2026-12-21

First public release. The plugin was developed privately before this release.

### Added

- Model provider profile for Paper Instruments Ultramarine
  (`ultramarine-1-flash`) on Chat Completions, with its 1,048,573-token context
  window.
- Reasoning effort mapped onto the three levels the API accepts (`low`, `high`,
  `max`), with "off" sent as `low`, so a turn takes one request instead of a
  400 and a retry.
- 429 `concurrency_limit_exceeded` classified as a rate limit (back off, keep
  the key) instead of a billing stop.
- Cost estimates from the list price, and `prompt_cache_key` for prompt cache
  routing.
- Offline tests through Hermes's own discovery, request builder, error
  classifier, pricing and metadata code, and a mutant control that removes each
  rule in turn and requires the suite to fail.
