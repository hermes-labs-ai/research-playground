# Did the answer finish, or did the connection stop?

A streamed reply can stop halfway without an error. If you use `ChatOpenAI` with a custom `base_url`, for example for vLLM or a gateway, `langchain-openai` 1.8.11 returns the part that arrived as an ordinary answer. One setting turns that into an error:

```python
ChatOpenAI(..., base_url=URL, require_finish_signal=True)
```

**This is a deliberate default.** Some OpenAI-compatible servers never send a finish signal, so LangChain does not require one from them.

## Run it

Use git and Python 3.11 to 3.14. No account or API key is needed. The replay was run with Python 3.11.15, 3.12.13, 3.13.15 and 3.14.7 on macOS (arm64).

```sh
git clone https://github.com/hermes-labs-ai/research-playground
cd research-playground/examples/unfinished-stream
python3 replay.py
```

The script installs the release from PyPI in a temporary environment of about 100 MB, removed when it finishes. The output looks like this, with the file path shortened.

```text
langchain-openai 1.8.11, langchain-core 1.9.7
  file:   .../langchain_openai/chat_models/base.py
  sha256: 390410d488298de7b7f3299ce21d609ba2d59bd2a7f8f109fea9d65add951979

reply     call      require_finish_signal  what the caller got
complete  stream()  not set                "Transfer approved only if the balance covers it."
complete  stream()  True                   "Transfer approved only if the balance covers it."
complete  invoke()  not set                "Transfer approved only if the balance covers it."
complete  invoke()  True                   "Transfer approved only if the balance covers it."
cut off   stream()  not set                "Transfer approved only if the balance"
cut off   stream()  True                   "Transfer approved only if the balance" then IncompleteStreamError
cut off   invoke()  not set                "Transfer approved only if the balance"
cut off   invoke()  True                   IncompleteStreamError

REPRODUCED: the cut-off reply came back as an ordinary answer by default, and raised an error with the setting on.
```

## Read the result

- **Complete.** The server ends the reply with `finish_reason: "stop"` and `[DONE]`. The setting changes nothing.
- **Cut off.** The server sends the first words and closes the connection normally, with neither ending. By default the caller cannot tell from the text that a condition is missing.
- **`invoke()`.** These rows use `streaming=True`, so `invoke()` reads a stream too. With the setting on, it raises instead of returning a message.
- **File and sha256.** Compare the digest with the source at the [`1.8.11` tag](https://github.com/langchain-ai/langchain/blob/langchain-openai%3D%3D1.8.11/libs/partners/openai/langchain_openai/chat_models/base.py).

The exit code is 0 for this table, 1 for any other result and 2 if the replay could not run. `python3 replay.py --server-finishes` is a control: the server ends the short reply properly, no error occurs, and the exit code is 1. Use `--version VERSION` to test another release or `--workdir DIR` to keep the environment. `python3 -m unittest` checks the verdict logic offline.

## Before you turn it on

- **Test one complete reply from your server first.** If the server never sends a finish signal, the setting makes every stream from it fail.
- **With `stream()`, text may already be on screen before the error.** Do not act on it until the stream ends normally.
- **A finish signal does not mean the answer is whole or right.** A reply that hits its token limit also sends one, with the reason `length`.

## Which versions

The setting and the error come from `langchain-core`, whose [1.9.3 release notes](https://github.com/langchain-ai/langchain/releases/tag/langchain-core%3D%3D1.9.3) list them. `langchain-openai` 1.8.8 already accepts the setting if a recent enough `langchain-core` is installed. We ran it with 1.9.7. With 1.9.2, the setting does not exist.

The [1.8.9 release notes](https://github.com/langchain-ai/langchain/releases/tag/langchain-openai%3D%3D1.8.9) say that release began to require a finish signal by default on OpenAI's own API. In the installed 1.8.11 code, `_requires_finish_signal` follows your setting if you give one. Otherwise the check is on by default for OpenAI's own address with the default client, and off for a `base_url` you set.

## What this does not show

The replay used a local server that sends fixed Chat Completions chunks, not vLLM or a named gateway. It did not test a live OpenAI stream, the Responses API or how often streams are cut off. A connection that breaks with a network error is a different case.
