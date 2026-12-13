# hermes-paperinstruments

Paper Instruments Ultramarine as a [Hermes Agent](https://github.com/NousResearch/hermes-agent)
model provider plugin.

Ultramarine (`ultramarine-1-flash`) is a reasoning chat model with a 1,048,573-token
context window, tool calls and image input, served through an OpenAI-style Chat
Completions API at `https://api.paperinstruments.com/v1`.

## Install

```sh
hermes plugins install https://github.com/butshouldwe/hermes-paperinstruments
```

Set `PAPERINSTRUMENTS_API_KEY`. No config block is needed: the provider appears in the
model picker as **Paper Instruments** with one model. Model provider plugins load
without `plugins.enabled`.

## What the plugin changes

Without the plugin, a `providers:` config entry reaches Ultramarine through Hermes's
generic OpenAI-compatible path. Measured on Hermes 0.21.6 on 2026-12-03
(`receipts/evidence/pi-provider/`):

| | Config entry | Plugin |
|---|---|---|
| Requests per turn | 2: the first is a 400 on `reasoning_effort`, Hermes retries without it | 1 |
| Reasoning effort actually used | always the server default, `max` | the level you pick |
| Context window | 256,000 (fallback) | 1,048,573 |
| Cost tracking | unknown | estimated from list price |
| Prompt cache routing | none | `prompt_cache_key` sent |

### Reasoning effort

The API accepts only `low`, `high` and `max`, and reasoning cannot be turned off.

| Hermes level | Sent |
|---|---|
| unset | nothing (server default, `max`) |
| `off`, `none`, `minimal`, `low` | `low` |
| `medium`, `high` | `high` |
| `xhigh`, `max`, `ultra` | `max` |

`off` sends `low`, because the API returns 400 for `none`.

### Errors

Hermes's built-in classifier handles Paper Instruments' documented errors correctly
except one, which the plugin overrides:

| Error | Built-in verdict | Plugin verdict |
|---|---|---|
| 429 `concurrency_limit_exceeded` | billing: stop, rotate the key | rate limit: back off and retry, keep the key |

Limits are per organization, so rotating keys does not help.
`receipts/evidence/pi-provider/builtin-verdicts.txt` has the built-in verdict for every
documented code.

### Pricing

Per 1M tokens, from `GET /v1/pricing` on 2026-12-03: $0.15 uncached input, $0.03 cached
input, $0.50 output. Reasoning tokens bill as output. Hermes shows these as estimates.

## Data handling

By default, Paper Instruments does not store API prompts or outputs and does not train on
them. It keeps operational metadata such as token counts and request settings. Its
inference providers can keep content for abuse prevention or a legal order. Details are
on [the data handling page](https://docs.paperinstruments.com/docs/ultramarine/data-handling).

## Tests

```sh
HERMES_AGENT_ROOT=/path/to/hermes-agent python3 -m unittest discover -s tests
HERMES_AGENT_ROOT=/path/to/hermes-agent python3 scripts/mutant_control.py
```

The suite installs the plugin into a throwaway `HERMES_HOME` and asserts through Hermes's
own discovery, request builder, error classifier, pricing and metadata code. It makes no
network calls. The mutant control removes each rule in turn and requires the suite to fail.

## License

MIT
