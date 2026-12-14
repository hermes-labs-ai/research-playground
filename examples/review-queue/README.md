# Who waits on Friday?

A team can review 25 flagged support tickets a week. Only 20 arrive. Can 15 still be waiting at close on Friday?

[Change the shift in your browser](https://molab.marimo.io/github/hermes-labs-ai/research-replay-labs/blob/main/examples/review-queue/review_queue.py/wasm) or run locally with [uv](https://docs.astral.sh/uv/) from this folder. The first run downloads marimo.

```sh
uvx marimo@0.26.1 run --sandbox review_queue.py
```

Start with the same weekly total and compare four arrivals per day with a Friday batch. Change the Friday share, the starting queue, or the shift length. Compare the extra time needed on Friday with the cost in minutes of extending every shift.

The model uses invented whole tickets. Arrivals precede each shift, reviews take a fixed time, and unfinished reviews cannot span shifts. Weekly slack counts whole review slots before considering arrival times. No detector runs here. The [companion exercise](https://colab.research.google.com/github/hermes-labs-ai/research-replay-labs/blob/main/notebooks/canary.ipynb#scrollTo=ticket-review) separates tickets waiting for review from checks waiting for retry.

## Adapt the week

Use `uvx marimo@0.26.1 edit --sandbox review_queue.py` locally. Replace the steady sequence in the results cell with five nonnegative whole numbers that sum to 20, such as `(2, 3, 7, 6, 2)`. Update the caption and introduction to match. Keep ticket text and private records out of the notebook.

Run the calculation tests with `uv run --no-project --with marimo==0.26.1 python -m unittest -v`. They independently compute the backlog from every possible suffix of the elapsed shifts, because a late arrival cannot use an earlier slot.
