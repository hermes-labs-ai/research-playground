# Check whether a Poisson prediction uses the fitted exposure

On eight synthetic rows, native Statsmodels predicts a mean count of **8.75** with the fitted offset and exposure. The released Python marginaleffects 0.6.2 adapter returned **2.5**, the mean after both inputs are reset. In this fixture the distinction survives a successful fit and a successful prediction call.

## Reproduce the released behavior

From the Research Playground root, use Python 3.13 and uv. The first run installs the packages.

```sh
scratch="$(mktemp -d)"
uv venv --python 3.13 "$scratch/venv"
uv pip install --python "$scratch/venv/bin/python" \
  'marginaleffects==0.6.2' 'statsmodels==0.15.0' 'numpy==2.5.5' \
  'pandas==3.1.2' 'polars==2.2.0' 'scipy==1.18.1'
env -u PYTHONPATH MPLCONFIGDIR="$scratch/mpl-cache" "$scratch/venv/bin/python" -B \
  examples/poisson-prediction/replay.py release
```

The fitted group rates are 2 and 3. To reconstruct the fitted counts, multiply each row's group rate by `exp(offset) * exposure`. The replay checks that relationship and prints `Released adapter: mean 2.5; fitted mean 8.75`. Inspect the native fitted predictions when you need the expected count at each row's fitted exposure. For new rows, pass the intended offset and exposure explicitly to the native prediction call.

## Compare the reviewed draft

The [upstream report](https://github.com/vincentarelbundock/marginaleffects/issues/1831) and [draft pull request](https://github.com/vincentarelbundock/marginaleffects/pull/1832) cover the issue. This comparison pins one unmerged commit for reproducibility.

```sh
git init --quiet "$scratch/draft"
git -C "$scratch/draft" fetch --quiet --depth 1 \
  https://github.com/vincentarelbundock/marginaleffects.git \
  2f8737c5f8ba45104f4b49fb1c06cc26c1bf1859
git -C "$scratch/draft" checkout --quiet --detach FETCH_HEAD
env PYTHONPATH="$scratch/draft/python" MPLCONFIGDIR="$scratch/mpl-cache" \
  "$scratch/venv/bin/python" -B examples/poisson-prediction/replay.py draft
```

| Call on the draft | Mean prediction |
| --- | ---: |
| `predictions(fitted)` | 8.75 |
| `predictions(fitted, offset=0)` | 5.5 |
| `predictions(fitted, exposure=1)` | 4.375 |
| `predictions(fitted, offset=0, exposure=1)` | 2.5 |
| `predictions(fitted, newdata=data)` | 2.5, with a warning |

The draft replay also checks row-specific inputs on a frame with repeated index labels and compares eight within-row contrasts against an analytic reference. Results apply to the pinned versions and the synthetic Poisson examples. Read the [Statsmodels GLM prediction reference](https://www.statsmodels.org/stable/generated/statsmodels.genmod.generalized_linear_model.GLM.predict.html) for native defaults.
