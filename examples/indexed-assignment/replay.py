"""Compare indexed assignment by shape and by exact destination coordinates."""

import jax
import jax.numpy as jnp
import jaxlib
import numpy as np
import torch


HEADS = 2
SLOTS = 4
FEATURES = 8
RING_SHAPE = (1, HEADS, SLOTS, FEATURES)


def expected_cells(seed, slots, context):
    expected = seed.copy()
    selected = np.zeros(RING_SHAPE, dtype=bool)
    for head in range(HEADS):
        for position, slot in enumerate(slots):
            for feature in range(FEATURES):
                cell = (0, head, slot, feature)
                expected[cell] = context[head, position, feature]
                selected[cell] = True
    return expected, selected


def selected_layout(seed, slots, getter):
    by_head = np.empty((HEADS, len(slots), FEATURES), dtype=seed.dtype)
    for head in range(HEADS):
        for position, slot in enumerate(slots):
            for feature in range(FEATURES):
                by_head[head, position, feature] = seed[0, head, slot, feature]
    if np.array_equal(getter, by_head):
        return "heads first"
    if np.array_equal(getter, by_head.swapaxes(0, 1)):
        return "slots first"
    raise AssertionError("Getter did not match either layout")


def assign(ring, index, values, functional):
    if functional:
        return ring.at[index].set(values)
    ring[index] = values
    return ring


def check_assignment(backend, seed, index, values, expected, selected, functional):
    ring = backend.asarray(seed.copy())
    try:
        updated = np.asarray(assign(ring, index, values, functional))
    except (ValueError, RuntimeError) as error:
        if not any(term in str(error).lower() for term in ("shape", "broadcast")):
            raise
        assert np.array_equal(np.asarray(ring), seed), "Rejected assignment changed ring"
        return "shape rejected"

    assert np.array_equal(updated[~selected], seed[~selected]), "Unselected cells changed"
    count = np.count_nonzero(updated[selected] != expected[selected])
    return f"{count}/{np.count_nonzero(selected)} selected mismatches"


def check_case(name, backend, slots, functional, expected_layout):
    seed = -1 - np.arange(np.prod(RING_SHAPE), dtype=np.int32).reshape(RING_SHAPE)
    context = np.arange(HEADS * len(slots) * FEATURES, dtype=np.int32).reshape(
        HEADS, len(slots), FEATURES
    )
    expected, selected = expected_cells(seed, slots, context)
    index_slots = backend.asarray(slots, dtype=backend.int32)
    index = (0, slice(None), index_slots, slice(None))
    getter = np.asarray(backend.asarray(seed)[index])
    layout = selected_layout(seed, slots, getter)
    assert layout == expected_layout, (name, slots, layout, expected_layout)
    print(f"{name} slots={slots} getter={getter.shape} ({layout})")
    rhs = backend.asarray(context)
    selected_count = np.count_nonzero(selected)
    correct = f"0/{selected_count} selected mismatches"
    incorrect = "shape rejected"
    if len(slots) == HEADS:
        incorrect = f"{2 * FEATURES}/{selected_count} selected mismatches"

    for label, values in (
        ("heads first", rhs),
        ("slots first", backend.swapaxes(rhs, 0, 1)),
    ):
        outcome = check_assignment(backend, seed, index, values, expected, selected, functional)
        assert outcome == (correct if label == expected_layout else incorrect), (
            name, slots, label, outcome
        )
        print(f"  {label}: {outcome}")

    batch_slice = (slice(0, 1), slice(None), index_slots, slice(None))
    outcome = check_assignment(backend, seed, batch_slice, rhs[None], expected, selected, functional)
    assert outcome == correct, outcome
    print(f"  batch slice with leading batch axis: {outcome}")


def main():
    jax.config.update("jax_platforms", "cpu")
    torch.set_default_device("cpu")
    torch.set_num_threads(1)
    assert jax.default_backend() == "cpu"
    print(
        f"NumPy {np.__version__}, JAX {jax.__version__} (jaxlib {jaxlib.__version__}), "
        f"PyTorch {torch.__version__}"
    )
    for name, backend, functional, layout in (
        ("NumPy", np, False, "slots first"),
        ("JAX", jnp, True, "slots first"),
        ("PyTorch", torch, False, "heads first"),
    ):
        for slots in ([1, 3, 2], [1, 3]):
            check_case(name, backend, slots, functional, layout)


if __name__ == "__main__":
    main()
