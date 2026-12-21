"""Check what the Poisson adapter does with two independently fitted inputs."""

import argparse
import warnings

import marginaleffects as me
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["release", "draft"])
    mode = parser.parse_args().mode
    data = pd.DataFrame(
        {
            "x": [0] * 4 + [1] * 4,
            "factor": [1, 2, 1, 3, 1, 1, 2, 3],
            "exposure_time": [1, 2, 3, 1, 2, 4, 2, 2],
            "count": [1, 9, 6, 6, 7, 11, 12, 18],
        }
    )
    data["log_factor"] = np.log(data["factor"])
    fitted = smf.glm(
        "count ~ x", data, family=sm.families.Poisson(),
        offset=data["log_factor"], exposure=data["exposure_time"],
    ).fit()
    native_counts = np.asarray(fitted.predict())
    unit_rates = np.where(data["x"] == 0, 2.0, 3.0)
    np.testing.assert_allclose(
        native_counts, unit_rates * data["factor"] * data["exposure_time"]
    )
    if mode == "release":
        estimates = me.predictions(fitted).data["estimate"].to_numpy()
        np.testing.assert_allclose(estimates, unit_rates)
        print(f"Released adapter: mean {estimates.mean():g}; fitted mean {native_counts.mean():g}")
        return

    covariance = np.asarray(fitted.cov_params())

    def check_predictions(label, output, rows, factor, exposure_time):
        expected = np.asarray(
            fitted.predict(rows, offset=np.log(factor), exposure=exposure_time)
        )
        design = np.column_stack([np.ones(len(rows)), rows["x"]])
        gradient = design * expected[:, None]
        errors = np.sqrt(np.einsum("ij,jk,ik->i", gradient, covariance, gradient))
        np.testing.assert_allclose(output.data["estimate"], expected, rtol=1e-7)
        np.testing.assert_allclose(output.data["std_error"], errors, rtol=1e-6)
        print(f"{label}: mean {expected.mean():g}; {len(rows)} estimates and SEs match")

    check_predictions(
        "Fitted rows", me.predictions(fitted), data, data["factor"], data["exposure_time"],
    )
    check_predictions(
        "Offset reset", me.predictions(fitted, offset=0), data, 1, data["exposure_time"],
    )
    check_predictions(
        "Exposure reset", me.predictions(fitted, exposure=1), data, data["factor"], 1,
    )
    check_predictions(
        "Both reset", me.predictions(fitted, offset=0, exposure=1), data, 1, 1,
    )

    with warnings.catch_warnings(record=True) as recorded:
        warnings.simplefilter("always")
        explicit_training = me.predictions(fitted, newdata=data)
    messages = [str(item.message) for item in recorded]
    assert any("supplied `newdata`" in msg and "exposure of 1" in msg for msg in messages)
    check_predictions("Explicit training data", explicit_training, data, 1, 1)

    # The two rows with index 7 represent different scenarios in newdata.
    scenarios = data.iloc[[7, 0, 7]].assign(factor=[3, 1, 1], exposure_time=[2, 1, 4])
    scenarios["log_factor"] = np.log(scenarios["factor"])
    result = me.predictions(
        fitted, newdata=scenarios, offset="log_factor", exposure="exposure_time",
    )
    np.testing.assert_array_equal(result.data["index"], [7, 0, 7])
    np.testing.assert_allclose(result.data["estimate"], [18, 2, 12])
    check_predictions(
        "Reordered duplicate index", result, scenarios, scenarios["factor"],
        scenarios["exposure_time"],
    )

    comparisons = me.comparisons(fitted, variables={"x": [0, 1]})
    duration = data["factor"].to_numpy() * data["exposure_time"].to_numpy()
    np.testing.assert_allclose(comparisons.data["estimate"], duration)
    # For x=1 minus x=0, the gradient at rates 3 and 2 is (3-2, 3)
    # times effective duration.
    gradient = duration[:, None] * np.array([1.0, 3.0])
    errors = np.sqrt(np.einsum("ij,jk,ik->i", gradient, covariance, gradient))
    np.testing.assert_allclose(comparisons.data["std_error"], errors, rtol=1e-6)
    print("Within-row comparison: all eight estimates and SEs match")


if __name__ == "__main__":
    main()
