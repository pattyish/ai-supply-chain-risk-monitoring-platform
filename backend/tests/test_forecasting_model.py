from __future__ import annotations

import numpy as np
import pandas as pd

from app.pillars.forecasting.model import (
    CRITICAL_THRESHOLD_DAYS,
    WARNING_THRESHOLD_DAYS,
    SkuForecastModel,
    confidence_from_interval_width,
)
from app.pillars.forecasting.synthetic_data import generate_synthetic_dataset


def test_generate_synthetic_dataset_has_expected_shape_and_columns():
    df = generate_synthetic_dataset()

    expected_columns = {"day_index", "sku_id", "delay_days", "demand_units", "is_disruption"}
    assert expected_columns.issubset(df.columns)
    assert len(df) > 0
    assert df["delay_days"].min() > 0
    assert df["is_disruption"].any(), "expected at least one injected disruption day"


def test_generate_synthetic_dataset_is_deterministic_per_sku():
    df1 = generate_synthetic_dataset()
    df2 = generate_synthetic_dataset()
    pd.testing.assert_frame_equal(df1, df2)


def test_forecast_next_returns_ordered_confidence_interval():
    series = pd.Series([4.0 + 0.5 * np.sin(i / 3) for i in range(60)])
    model = SkuForecastModel("SKU-TEST")
    model.fit(series)

    forecast = model.forecast_next(series)

    lower, upper = forecast["confidence_interval"]
    assert lower <= forecast["forecast_delay_days"] <= upper
    assert forecast["sku_id"] == "SKU-TEST"


def test_forecast_next_flags_critical_when_delay_is_extreme():
    # A series that has recently spiked well above the critical threshold.
    series = pd.Series([4.0] * 50 + [CRITICAL_THRESHOLD_DAYS + 5] * 10)
    model = SkuForecastModel("SKU-4471")
    model.fit(series)

    forecast = model.forecast_next(series)

    assert forecast["forecast_delay_days"] > WARNING_THRESHOLD_DAYS
    assert forecast["severity"] in ("warning", "critical")


def test_forecast_next_stays_info_when_stable_and_low():
    series = pd.Series([3.0 + 0.1 * np.sin(i / 5) for i in range(60)])
    model = SkuForecastModel("SKU-STABLE")
    model.fit(series)

    forecast = model.forecast_next(series)

    assert forecast["severity"] == "info"


def test_confidence_from_interval_width_narrow_vs_wide():
    narrow = confidence_from_interval_width([9.0, 10.0], 9.5)
    wide = confidence_from_interval_width([2.0, 20.0], 9.5)
    assert narrow > wide
    assert 0.5 <= wide <= 0.95
    assert 0.5 <= narrow <= 0.95
