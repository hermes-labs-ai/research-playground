# Why did Claude reject a request that your code never wrote?

Your code calls LangChain, and LangChain writes the request. With extended thinking on, Anthropic does not accept a forced tool choice. Record the request built from the same code by two published releases of `langchain-anthropic`, one from before the fix and one from after.

## Run it

Use git and Python 3.10, 3.11, 3.12, 3.13 or 3.14. No account or API key is needed.

```sh
git clone https://github.com/hermes-labs-ai/research-playground
cd research-playground/examples/forced-tool-choice
python3 replay.py
```

The script installs each release from PyPI in its own temporary environment. Expect about half a minute and 150 MB of temporary disk, removed when it finishes. The output looks like this, with the file paths and the warning shortened.

```text
langchain-anthropic 1.3.4
  forced:  thinking=enabled  tool_choice=any
  auto:    thinking=enabled  tool_choice=auto
  warning: none
  file:    .../langchain_anthropic/chat_models.py
  sha256:  860f45d423368d6d9598f98cb4400f5d931ce3399646d0cc1ffea896315af1d6

langchain-anthropic 1.3.5
  forced:  thinking=enabled  tool_choice=(not sent)
  auto:    thinking=enabled  tool_choice=auto
  warning: tool_choice is forced but thinking is enabled. ...
  file:    .../langchain_anthropic/chat_models.py
  sha256:  051b2dde27c4434da6da91c7e6710c384b7caa5d524141b68b330181bcf06124

Other installed packages: identical (37)
REPRODUCED: forced tool_choice with thinking sent in 1.3.4, left out in 1.3.5.
```

## Read the result

- **Forced.** The code asks for `tool_choice="any"`, which means Claude must call a tool. The line shows what arrived at a recording server on your computer. The first release sends the forced choice together with thinking. The second leaves it out.
- **Auto.** The same request with `tool_choice="auto"`, which is allowed. It arrives unchanged from both releases, so the recorder does see a tool choice when one is sent.
- **Warning.** What LangChain told the caller about the forced choice.
- **File and sha256.** The installed code that built the request. Compare the digests with the source at [`1.3.4`](https://github.com/langchain-ai/langchain/blob/langchain-anthropic%3D%3D1.3.4/libs/partners/anthropic/langchain_anthropic/chat_models.py) and [`1.3.5`](https://github.com/langchain-ai/langchain/blob/langchain-anthropic%3D%3D1.3.5/libs/partners/anthropic/langchain_anthropic/chat_models.py).
- **Other installed packages.** When they are identical, `langchain-anthropic` is the only package that changed. The count can vary. Release 1.3.5 also contains other changes.

The exit code is 0 for this result, 1 for any other result and 2 if the comparison could not run. Try `python3 replay.py --before 1.3.5` to see it fail. Add `--after VERSION` to test another release or `--workdir DIR` to keep both environments. `python3 -m unittest` checks the verdict logic offline.

## What this shows

This shows the request LangChain sent, not the rejection. It calls no model and no Anthropic service. The local server records each request and gives a fixed reply. It does not check Anthropic's rules. The rejection is known from the traceback in [issue #35539](https://github.com/langchain-ai/langchain/issues/35539) and from Anthropic's [extended thinking reference](https://platform.claude.com/docs/en/build-with-claude/extended-thinking/reference), which allows only `auto` and `none`.

The fix has a cost. Without the forced choice, Claude may answer without calling the tool, which is why LangChain warns.

The replay covers `thinking.type: "enabled"` only. Anthropic now calls that setting deprecated, and newer Claude models reject it. The request names Claude Haiku 4.5, which the reference lists as supporting it. Adaptive thinking is not tested. The replay calls `bind_tools` directly. The issue reached the same code through `create_agent` with a response schema, which this does not run.

## Where the fix came from

A user reported the error in [issue #35539](https://github.com/langchain-ai/langchain/issues/35539). Hermes Labs wrote the fix, and LangChain maintainers merged it in [PR #35544](https://github.com/langchain-ai/langchain/pull/35544). It was first released in 1.3.5, as listed in the [release notes](https://github.com/langchain-ai/langchain/releases/tag/langchain-anthropic%3D%3D1.3.5). The [case study](https://hermes-labs.ai/case-studies/fixing-langchain-thinking-tools-crash) explains the cause and the change.
