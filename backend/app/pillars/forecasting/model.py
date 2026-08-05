"""Gradient-boosting forecast of next-period lane delay-days per SKU, with an
80% prediction interval from in-sample residual quantiles, and threshold
checks the runner uses to decide whether to emit a `RiskEvent`.

Simple gradient boosting (scikit-learn) rather than a heavier time-series
stack, per project scope - this is a demo, not a forecasting research project.
A single squared-error model gives the point forecast; three independent
quantile-loss models were tried and dropped because with only a handful of
disruption-day training rows, sklearn's quantile/absolute-error losses
frequently failed to split at all (predicting the flat in-sample median
regardless of input) - residual quantiles around one well-fit point model
are far more robust at this data scale.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor

WARNING_THRESHOLD_DAYS = 8.0
CRITICAL_THRESHOLD_DAYS = 15.0

LAGS = (1, 2, 3, 7)


def _build_features(series: pd.Series) -> pd.DataFrame:
    df = pd.DataFrame({"y": series})
    for lag in LAGS:
        df[f"lag_{lag}"] = series.shift(lag)
    df["rolling_mean_7"] = series.shift(1).rolling(7, min_periods=3).mean()
    return df.dropna()


class SkuForecastModel:
    """One model per SKU, fit on that SKU's delay-days history."""

    def __init__(self, sku_id: str) -> None:
        self.sku_id = sku_id
        self._model = GradientBoostingRegressor(
            loss="squared_error", n_estimators=150, max_depth=3, random_state=42
        )
        self._feature_cols: list[str] = []
        self._residual_low = 0.0
        self._residual_high = 0.0
        self._fitted = False

    def fit(self, delay_series: pd.Series) -> None:
        features = _build_features(delay_series)
        self._feature_cols = [c for c in features.columns if c != "y"]
        X, y = features[self._feature_cols], features["y"]
        self._model.fit(X, y)

        in_sample_pred = self._model.predict(X)
        residuals = y.to_numpy() - in_sample_pred
        self._residual_low = float(np.quantile(residuals, 0.1))
        self._residual_high = float(np.quantile(residuals, 0.9))
        self._fitted = True

    def forecast_next(self, delay_series: pd.Series) -> dict:
        if not self._fitted:
            self.fit(delay_series)

        last_features = {}
        for lag in LAGS:
            last_features[f"lag_{lag}"] = delay_series.iloc[-lag]
        last_features["rolling_mean_7"] = delay_series.iloc[-7:].mean()
        X_next = pd.DataFrame([last_features])[self._feature_cols]

        median = float(self._model.predict(X_next)[0])
        lower = max(0.0, median + self._residual_low)
        upper = max(lower, median + self._residual_high)

        if median >= CRITICAL_THRESHOLD_DAYS:
            severity = "critical"
        elif median >= WARNING_THRESHOLD_DAYS:
            severity = "warning"
        else:
            severity = "info"

        return {
            "sku_id": self.sku_id,
            "forecast_delay_days": round(median, 1),
            "confidence_interval": [round(lower, 1), round(upper, 1)],
            "severity": severity,
            "warning_threshold_days": WARNING_THRESHOLD_DAYS,
            "critical_threshold_days": CRITICAL_THRESHOLD_DAYS,
            "recent_actual_delay_days": round(float(delay_series.iloc[-1]), 1),
        }


def confidence_from_interval_width(interval: list[float], median: float) -> float:
    """Narrower interval relative to the median -> higher confidence, mapped
    into a reasonable [0.5, 0.95] band for the unified event schema."""
    width = max(interval[1] - interval[0], 0.01)
    ratio = width / max(median, 0.01)
    confidence = 1.0 - min(ratio, 0.9) * 0.5
    return round(max(0.5, min(0.95, confidence)), 2)


def build_models(dataset: pd.DataFrame) -> dict[str, SkuForecastModel]:
    models: dict[str, SkuForecastModel] = {}
    for sku_id, group in dataset.groupby("sku_id"):
        series = group.sort_values("day_index")["delay_days"].reset_index(drop=True)
        model = SkuForecastModel(sku_id)
        model.fit(series)
        models[sku_id] = model
    return models


def simulate_next_day(dataset: pd.DataFrame, sku_id: str, rng: np.random.Generator) -> pd.DataFrame:
    """Appends one new synthetic day of data for `sku_id`, occasionally
    injecting a fresh disruption, so the runner has "new" data to forecast
    against on each loop iteration during a live demo."""
    group = dataset[dataset["sku_id"] == sku_id].sort_values("day_index")
    last = group.iloc[-1]
    next_index = int(last["day_index"]) + 1

    base_delay = float(group["delay_days"].tail(14).median())
    delay = max(0.5, base_delay + rng.normal(0, 0.5))
    demand = max(10, int(last["demand_units"] + rng.normal(0, 0.05 * last["demand_units"])))
    is_disruption = bool(rng.random() < 0.12)  # elevated vs. historical, for a livelier demo
    if is_disruption:
        delay *= rng.uniform(2.0, 4.0)
        demand = int(demand * rng.uniform(0.7, 0.9))

    new_row = pd.DataFrame(
        [
            {
                "day_index": next_index,
                "sku_id": sku_id,
                "delay_days": round(delay, 2),
                "demand_units": demand,
                "is_disruption": is_disruption,
            }
        ]
    )
    return pd.concat([dataset, new_row], ignore_index=True)
