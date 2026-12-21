# Check which cells an indexed assignment updates

An assignment can accept the expected shape and still move values to the wrong cells. Compare NumPy, JAX and PyTorch using distinct source values, a scalar reference loop, and a check on the untouched cells.

## Run the comparison

From the Research Playground root, use Python 3.14 and uv on a machine with wheels for the pinned versions. The first run installs the dependencies. On macOS arm64 the checks ran on the CPU with networking disabled after installation.

```sh
uv run --no-project --python 3.14 \
  --with 'numpy==2.5.1' --with 'jax==0.12.2' \
  --with 'jaxlib==0.12.2' --with 'torch==2.16.0' \
  python -B examples/indexed-assignment/replay.py
```

The destination is `ring[0, :, slots, :]` in an array of shape `(1, 2, 4, 8)`. The desired cell value is `ring[0, head, slots[position], feature] = ctx[head, position, feature]`.

| Tested framework | Getter shape with three slots | Accepted layout with three slots | Wrong layout with two slots |
| --- | --- | --- | --- |
| NumPy | `(3, 2, 8)` | Slots first | 16 of 32 selected cells differ |
| JAX | `(3, 2, 8)` | Slots first | 16 of 32 selected cells differ |
| PyTorch | `(2, 3, 8)` | Heads first | 16 of 32 selected cells differ |

With two heads and two slots, both layouts fit `(2, 2, 8)`. The wrong order first becomes visible when you check each value. Keep the batch dimension in the destination index using `ring[0:1, :, slots, :]` and supply `ctx[None]`. The replay found zero mismatches in all three libraries with both slot lists. For JAX, apply the update with `ring.at[index].set(values)`.

The test covers in-bounds, unique slot indices and the pinned CPU implementations. It was prompted by the [cross-framework question in MLX issue #5203](https://github.com/ml-explore/mlx/issues/5203#issuecomment-7911313450). The script compares the other three libraries.
