# Did the model ignore the instruction, or never receive it?

A long chat gets trimmed to fit a limit. If the trim removes the system message, the next request goes out without its instructions. Compare one synthetic chat history in two published releases of Semantic Kernel for Python, one from before the fix and one from after.

## Run it

Use git and Python 3.10, 3.11, 3.12 or 3.13. No account or API key is needed.

```sh
git clone https://github.com/hermes-labs-ai/research-playground
cd research-playground/examples/system-prompt-truncation
python3 replay.py
```

The script installs each release from PyPI in its own temporary environment. Expect about one minute and 700 MB of temporary disk, removed when it finishes. The output looks like this, with the file paths shortened.

```text
semantic-kernel 1.41.0  assistant, user, assistant
  opening instruction: gone
  file:   .../semantic_kernel/contents/history_reducer/chat_history_truncation_reducer.py
  sha256: 6759ff11850aaa364b0ed5cd8bb4d7c788bb640ca3d3614548e277edfc8cd9b6

semantic-kernel 1.41.1  system, user, assistant
  opening instruction: kept
  file:   .../semantic_kernel/contents/history_reducer/chat_history_truncation_reducer.py
  sha256: f0d8ecaf250d41e0494dd7e0cf8d3f5436eda42e962786386effd8ab9cffb0e1

Other installed packages: identical (93)
REPRODUCED: system message lost in 1.41.0, kept in 1.41.1.
```

The replay was run on macOS (arm64) with Python 3.10.20, 3.11.15, 3.12.13 and 3.13.15, with the same roles, digests and verdict each time. The count of other packages was 96 on 3.10, 94 on 3.11 and 93 on 3.12 and 3.13. On Python 3.14.7 it exits 2 before installing anything.

## Read the result

- **Roles.** The history starts with one system message and four question and answer pairs. Both releases trim those nine messages to three. Only the second still starts with `system`.
- **Opening instruction.** Whether the text `Reply only in JSON.` is still in the history.
- **File and sha256.** The installed code that did the trimming. Compare the digests with the source at [`python-1.41.0`](https://github.com/microsoft/semantic-kernel/blob/python-1.41.0/python/semantic_kernel/contents/history_reducer/chat_history_truncation_reducer.py) and [`python-1.41.1`](https://github.com/microsoft/semantic-kernel/blob/python-1.41.1/python/semantic_kernel/contents/history_reducer/chat_history_truncation_reducer.py).
- **Other installed packages.** When they are identical, the Semantic Kernel release is the only package that changed.

The exit code is 0 for this result, 1 for any other result and 2 if the comparison could not run. Try `python3 replay.py --before 1.41.1` to see it fail. Add `--after VERSION` to test another release or `--workdir DIR` to keep both environments. `python3 -m unittest` checks the verdict logic offline.

## What this shows

This replays one synthetic history through the truncation reducer of two published Semantic Kernel Python releases. It calls no model and runs no agent, so it shows what the reducer would hand to a model, not what a model does with it. It does not exercise the summarization reducer, which the same pull request also fixed. A pass on your own version covers this example only.

## Where the fix came from

A user reported the missing system prompt in [issue #12612](https://github.com/microsoft/semantic-kernel/issues/12612). Hermes Labs wrote the fix, and Microsoft maintainers merged it in [PR #13610](https://github.com/microsoft/semantic-kernel/pull/13610). It was first released in 1.41.1, as listed in the [release notes](https://github.com/microsoft/semantic-kernel/releases/tag/python-1.41.1). The [case study](https://hermes-labs.ai/case-studies/fixing-semantic-kernel-deleted-system-prompts) explains the cause and the change.
