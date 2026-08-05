"""Generates (or loads a cached) synthetic supply-chain time series: daily
demand and lane delay-days per SKU, with weekly seasonality, a mild trend, and
randomly-injected multi-day disruption spikes (~5% of days, 2-4x normal delay)
resembling port congestion / supplier delays.
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from app.config import get_settings
from app.seed.demo_entities import SKUS

logger = logging.getLogger("signalone.forecasting.synthetic_data")

HISTORY_DAYS = 180
DISRUPTION_DAY_PROBABILITY = 0.05
DISRUPTION_MIN_MULTIPLIER = 2.0
DISRUPTION_MAX_MULTIPLIER = 4.0
DISRUPTION_MIN_DURATION_DAYS = 2
DISRUPTION_MAX_DURATION_DAYS = 6


def _generate_series(sku_id: str, seed: int, n_days: int = HISTORY_DAYS) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    days = np.arange(n_days)

    base_delay = rng.uniform(3.0, 6.0)
    weekly_season = 1.2 * np.sin(2 * np.pi * days / 7)
    trend = days * rng.uniform(0.005, 0.02)
    noise = rng.normal(0, 0.4, size=n_days)
    delay = base_delay + weekly_season + trend + noise

    base_demand = rng.uniform(400, 1200)
    monthly_season = 0.15 * base_demand * np.sin(2 * np.pi * days / 30)
    demand_noise = rng.normal(0, 0.05 * base_demand, size=n_days)
    demand = base_demand + monthly_season + demand_noise

    is_disruption = np.zeros(n_days, dtype=bool)
    day = 0
    while day < n_days:
        if rng.random() < DISRUPTION_DAY_PROBABILITY:
            duration = int(rng.integers(DISRUPTION_MIN_DURATION_DAYS, DISRUPTION_MAX_DURATION_DAYS + 1))
            multiplier = rng.uniform(DISRUPTION_MIN_MULTIPLIER, DISRUPTION_MAX_MULTIPLIER)
            end = min(day + duration, n_days)
            delay[day:end] *= multiplier
            demand[day:end] *= rng.uniform(0.7, 0.9)  # demand dips during disruption
            is_disruption[day:end] = True
            day = end
        else:
            day += 1

    return pd.DataFrame(
        {
            "day_index": days,
            "sku_id": sku_id,
            "delay_days": np.clip(delay, 0.5, None).round(2),
            "demand_units": np.clip(demand, 10, None).round(0).astype(int),
            "is_disruption": is_disruption,
        }
    )


def generate_synthetic_dataset() -> pd.DataFrame:
    frames = [_generate_series(sku["id"], seed=hash(sku["id"]) % (2**32)) for sku in SKUS]
    return pd.concat(frames, ignore_index=True)


def load_or_generate_dataset() -> pd.DataFrame:
    settings = get_settings()
    path = settings.synthetic_data_path
    if path.exists():
        return pd.read_csv(path)

    df = generate_synthetic_dataset()
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    logger.info("generated synthetic supply chain dataset at %s (%s rows)", path, len(df))
    return df


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    load_or_generate_dataset()
