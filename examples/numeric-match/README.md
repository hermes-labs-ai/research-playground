# Can an evaluation mark the wrong number correct?

Yes. In Inspect AI 0.3.297, the scorer `match(numeric=True)` accepts 1234599 when the answer is 1234567. It rounds both numbers to five significant digits before comparing them. Release 0.3.298 compares whole numbers exactly. This replay scores the same six answers in both releases.

## Run it

Use git and Python 3.11 to 3.14. No account or API key is needed. The replay was run with Python 3.11.15, 3.12.13, 3.13.15 and 3.14.7 on macOS (arm64). Inspect AI does not install on Python 3.10.

```sh
git clone https://github.com/hermes-labs-ai/research-playground
cd research-playground/examples/numeric-match
python3 replay.py
```

The script installs each release from PyPI in its own temporary environment. Expect about half a minute and 500 MB of temporary disk, removed when it finishes. The output looks like this, with the file paths shortened.

```text
inspect-ai 0.3.297
     target     answer  score  accuracy
    1234567    1234599  C      1.0
     100001     100002  C      1.0
   20261227   20261231  C      1.0
         42         43  I      0.0
    1234567    1234567  C      1.0
   1234.567   1234.599  C      1.0
  file:    .../inspect_ai/scorer/_common.py
  sha256:  fab712bc307f26b97643ed846a7d1fc4dbb4a4b14153e2deefedaad498a35892

inspect-ai 0.3.298
     target     answer  score  accuracy
    1234567    1234599  I      0.0
     100001     100002  I      0.0
   20261227   20261231  I      0.0
         42         43  I      0.0
    1234567    1234567  C      1.0
   1234.567   1234.599  C      1.0
  file:    .../inspect_ai/scorer/_common.py
  sha256:  50bd8a6b2410c5982f369b8df07f340b72379583a6599fc0c9e9d91de499f434

Other installed packages: identical (80)
REPRODUCED: three wrong whole numbers scored correct in 0.3.297 and incorrect in 0.3.298.
```

## Read the result

- **Score.** `C` is correct and `I` is incorrect. Each row is a complete evaluation of one question, so its accuracy is 1.0 or 0.0.
- **First three rows.** Wrong whole numbers that round to the same five significant digits as the target. Only these rows change.
- **42 and 43.** A wrong answer that both releases catch. Whole numbers of up to five digits were already compared exactly.
- **Last row.** A wrong decimal that still passes in 0.3.298.
- **File and sha256.** The installed code that compares the numbers. Compare the digests with the source at [`0.3.297`](https://github.com/UKGovernmentBEIS/inspect_ai/blob/0.3.297/src/inspect_ai/scorer/_common.py) and [`0.3.298`](https://github.com/UKGovernmentBEIS/inspect_ai/blob/0.3.298/src/inspect_ai/scorer/_common.py).
- **Other installed packages.** When they are identical, `inspect-ai` is the only package that changed. The count can vary. Release 0.3.298 also contains other changes.

The exit code is 0 for this result, 1 for any other result and 2 if the comparison could not run. Try `python3 replay.py --before 0.3.298` to see it fail. Add `--after VERSION` to test another release or `--workdir DIR` to keep both environments and the logs. `python3 -m unittest` checks the verdict logic offline.

## Rescore an old log

If you used `match(numeric=True)` with whole-number answers of six or more digits, install 0.3.298 and score the saved replies again:

```sh
inspect score OLD.eval --model mockllm/model --scorer match -S numeric=true --action overwrite --output-file RESCORED.eval
```

On a mock log written by 0.3.297, this changed the accuracy of a near miss from 1.0 to 0.0. A log with the exact answer stayed at 1.0. `OLD.eval` was not changed.

- **Trust the log first.** Inspect AI warns that this command can run code named in the log.
- **Repeat your own arguments.** If you set `location`, add it again, for example `-S location=any`.
- **Other scorers.** `RESCORED.eval` keeps only the new `match` score. Scores from other scorers stay in `OLD.eval`.
- **No model is needed.** `match` reads the saved reply. `--model mockllm/model` stops Inspect AI from loading the log's original model, which can require its package or key.
- **Do not compare the `answer` saved with the score.** It is rounded, for example `1.2346e+06`.

## What this does not show

Decimals and other non-integers are still compared at five significant digits. The replay tests one scorer with six made-up answers from a mock model. It does not show that any published result was wrong.

## Where the fix came from

Ishan Nerlekar reported the problem in [issue #6537](https://github.com/UKGovernmentBEIS/inspect_ai/issues/6537) and wrote the fix in [PR #7325](https://github.com/UKGovernmentBEIS/inspect_ai/pull/7325). The maintainers merged it on 2026-12-15, and it was first released in 0.3.298. Hermes Labs wrote only this replay.
