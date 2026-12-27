# Can a valid object hold the wrong answer?

Your code asks Claude for a refund decision through LangChain and gets a `Refund` object with the right fields and types. It can still be the wrong decision. Claude's reply can hold a draft before the final answer, or arrive marked for discard. This replay gives five fixed replies to two published releases of `langchain-anthropic` and prints the object each one returns.

**The replies are synthetic.** No model runs. This shows how LangChain parses a reply, not how often Claude sends one like it.

## Run it

Use git and Python 3.11 to 3.14. No account or API key is needed. The replay was run with Python 3.11.15, 3.12.13, 3.13.15 and 3.14.7 on macOS (arm64). Other systems were not tried.

```sh
git clone https://github.com/hermes-labs-ai/research-playground
cd research-playground/examples/last-text-block
python3 replay.py
```

The script installs each release from PyPI in its own temporary environment. Expect about half a minute and 210 MB of temporary disk, removed when it finishes. `pip` uses your proxy settings to reach PyPI. The replay removes them, and any Anthropic or LangSmith settings, before it parses the replies. The output looks like this, with the file paths shortened.

```text
langchain-anthropic 1.9.2
  final answer only:                     approved=False, amount=0
  draft, then final answer:              approved=True, amount=900
  draft, schema_enforcement_failed:      approved=True, amount=900
  tool call:                             approved=True, amount=900
  tool call, schema_enforcement_failed:  approved=True, amount=900
  file:   .../langchain_anthropic/chat_models.py
  sha256: 3dd70e59e6ac79a74029e5e24bbcdb8c0dcb8301c80fec8985c6874f4383876b
  file:   .../langchain_anthropic/output_parsers.py
  sha256: 21da25a6add07f73a1c6c8e772267f3f94911646b45f646bc7393acc99866a28

langchain-anthropic 1.9.3
  final answer only:                     approved=False, amount=0
  draft, then final answer:              approved=False, amount=0
  draft, schema_enforcement_failed:      raised OutputParserException
  tool call:                             approved=True, amount=900
  tool call, schema_enforcement_failed:  raised OutputParserException
  file:   .../langchain_anthropic/chat_models.py
  sha256: aa9bc9402ebf85ee92298a04ed6df91ec46b5a66e485b85420ce640085b6ea04
  file:   .../langchain_anthropic/output_parsers.py
  sha256: 902c16570d8468728f3ee66216d76f4ba0001448b5384b586bece3c2cefb02a2

Other installed packages: identical (38)
REPRODUCED: 1.9.2 returns the draft, 1.9.3 returns the final answer and rejects the replies marked for discard.
```

## Read the result

- **Draft, then final answer.** Two text blocks. The first says approved, 900. The last says not approved, 0. Anthropic's [structured outputs page](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) says to read the JSON from the last `text` block when you use server tools, such as web search. Release 1.9.2 returns the first one.
- **`schema_enforcement_failed`.** The reply carries this stop reason. Anthropic's [stop reasons page](https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons) says that, in rare cases, a response might not match your schema, and that on models later than Claude 5.5 this stop reason can tell you when. It says to discard the response and not run its tool calls. Release 1.9.2 returns an object anyway. The draft here does fit the schema, so nothing but the stop reason gives it away.
- **Final answer only** and **tool call.** Two controls. Both releases handle them the same way. The text replies use `method="json_schema"`, and the tool calls use the default method of `with_structured_output`.
- **The tool-call rows test the parser only.** In 1.9.2 the default method forces the tool call, and Anthropic [rejects forced tool use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools) on Claude Opus 5.6, the model named here. It also does not mark the tool as strict, and Anthropic describes this stop reason only for structured outputs and strict tools. The three `json_schema` rows do not have this limit.
- **File and sha256.** The installed code that builds the parser and parses the reply. Compare the digests with the source at [`1.9.2`](https://github.com/langchain-ai/langchain/tree/langchain-anthropic%3D%3D1.9.2/libs/partners/anthropic/langchain_anthropic) and [`1.9.3`](https://github.com/langchain-ai/langchain/tree/langchain-anthropic%3D%3D1.9.3/libs/partners/anthropic/langchain_anthropic).
- **Other installed packages.** `langchain-core` is pinned to 1.9.7 on both sides. The count can vary with your Python version.

The exit code is 0 for this result, 1 for any other result and 2 if the comparison could not run. Try `python3 replay.py --before 1.9.3` to see it fail. Add `--after VERSION` to test another release or `--workdir DIR` to keep both environments. `python3 -m unittest` checks the verdict logic offline.

## What to do

Upgrade to `langchain-anthropic` 1.9.3 or later. On Claude Opus 5.6, use `method="json_schema"`. If you cannot upgrade, pass `include_raw=True` and check `result["raw"].response_metadata["stop_reason"]` before you act. In 1.9.2 it does show `schema_enforcement_failed`, while `result["parsed"]` still holds an object and `result["parsing_error"]` is `None`. The stop reason does not catch the draft, because that reply ends normally with `end_turn`. For that one, parse the last text block of `result["raw"]` yourself.

## What this does not show

The replay calls `invoke` with a Pydantic schema. It does not cover streaming, a dictionary schema or `create_agent`, and it was not run against Anthropic.

LangChain made these changes. The [1.9.3 release notes](https://github.com/langchain-ai/langchain/releases/tag/langchain-anthropic%3D%3D1.9.3) list #42593 for parsing structured output from the last text block. The [comparison of the two releases](https://github.com/langchain-ai/langchain/compare/langchain-anthropic%3D%3D1.9.2...langchain-anthropic%3D%3D1.9.3) shows all the code that changed. Hermes Labs wrote only this replay.
