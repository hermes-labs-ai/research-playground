# Is the metric broken, or was there nothing to score?

A filter that matches nothing leaves an evaluation set empty. The evaluation then stops with an error. Does the error point to the empty set? Run the same small evaluation in two published releases of DSPy, one from before the fix and one from after.

## Run it

Use git and Python 3.10, 3.11, 3.12, 3.13 or 3.14. No account or API key is needed. On 27 December 2026 the replay reproduced the result on each of those five versions, on macOS (arm64). Other systems were not tried.

```sh
git clone https://github.com/hermes-labs-ai/research-playground
cd research-playground/examples/empty-evaluation-set
python3 replay.py
```

The script installs each release from PyPI in its own temporary environment. Expect about one minute and 800 MB of temporary disk, removed when it finishes. The output looks like this, with the file paths shortened.

```text
dspy 3.3.1  ZeroDivisionError: division by zero
  one example: score 100.0
  raised in:   evaluate.py, line 182
  file:   .../dspy/evaluate/evaluate.py
  sha256: 6bf5515f96c808a18fe1a3c9413f4289feb3028f51463ba4b81158d1ad4b89ed

dspy 3.4.0  ValueError: devset must contain at least one example, got an empty devset.
  one example: score 100.0
  raised in:   evaluate.py, line 158
  file:   .../dspy/evaluate/evaluate.py
  sha256: 311a988e5684fbcd0302b5a990b67c3205d18d3138a8a4c5a280fe5d0a1f60fa

Other installed packages: identical (68)
REPRODUCED: empty evaluation set, division error in 3.3.1, names the devset in 3.4.0.
```

## Read the result

- **Error.** What DSPy raised when the evaluation set, which it calls `devset`, was empty. Only the second message names the cause.
- **One example.** A check that the setup works. The same program and metric score one example first, and both releases give 100.0.
- **Raised in.** In 3.3.1, line 182 is a logging line that divides by the number of examples. In 3.4.0, line 158 is a check that runs before any scoring.
- **File and sha256.** The installed code that ran the evaluation. Compare the digests with the source at [`3.3.1`](https://github.com/stanfordnlp/dspy/blob/3.3.1/dspy/evaluate/evaluate.py) and [`3.4.0`](https://github.com/stanfordnlp/dspy/blob/3.4.0/dspy/evaluate/evaluate.py).
- **Other installed packages.** When they are identical, the DSPy release is the only package that changed. The count can vary with your Python version.

The exit code is 0 for this result, 1 for any other result and 2 if the comparison could not run. Try `python3 replay.py --before 3.4.0` to see it fail. Add `--after VERSION` to test another release or `--workdir DIR` to keep both environments. `python3 -m unittest` checks the verdict logic offline.

## What this shows

Both releases stop on an empty evaluation set. The fix changes what the error tells you, not whether you get one, and no wrong score was reported before it. The program here returns a fixed answer, so nothing is measured about a model. The example covers an empty list passed to `Evaluate` and nothing else in DSPy.

## Where the fix came from

A comment on the closed [PR #1193](https://github.com/stanfordnlp/dspy/pull/1193) suggested a more helpful exception than divide by zero. Hermes Labs wrote the fix, and DSPy maintainers merged it in [PR #9978](https://github.com/stanfordnlp/dspy/pull/9978). The first stable release with it is 3.4.0, as listed in the [release notes](https://github.com/stanfordnlp/dspy/releases/tag/3.4.0). The 3.4.0b1 prerelease already had it. The [case study](https://hermes-labs.ai/case-studies/fixing-dspy-empty-devset) explains the cause and the change.
