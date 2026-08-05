"""Background task loop for the forecasting pillar: every N seconds, advance
the synthetic time series by one simulated day per SKU, re-forecast, and emit
a `RiskEvent` whenever the forecast (re-)crosses a risk threshold.
"""

from __future__ import annotations

import asyncio
import logging

import numpy as np

from app.config import get_settings
from app.core.event_bus import event_bus
from app.core.event_schema import RiskEventCreate
from app.core.pillar_status import pillar_status_tracker
from app.pillars.forecasting.macro_conditions import get_latest_signal
from app.pillars.forecasting.model import (
    build_models,
    confidence_from_interval_width,
    simulate_next_day,
)
from app.pillars.forecasting.synthetic_data import load_or_generate_dataset
from app.seed.demo_entities import FACILITIES, get_sku

logger = logging.getLogger("signalone.forecasting.runner")


async def run_forecasting_pillar_forever() -> None:
    settings = get_settings()
    pillar_status_tracker.set("forecasting", "processing", "building forecast models")

    dataset = await asyncio.to_thread(load_or_generate_dataset)
    models = await asyncio.to_thread(build_models, dataset)
    rng = np.random.default_rng()

    # Tracks last-emitted severity per SKU so we only emit on a *change*
    # (new breach or escalation), not every single loop tick.
    last_emitted_severity: dict[str, str] = {}

    pillar_status_tracker.set("forecasting", "online", "monitoring shipments and inventory")

    while True:
        try:
            pillar_status_tracker.set("forecasting", "processing", "checking for new delay risks")
            for sku_id, model in models.items():
                dataset = simulate_next_day(dataset, sku_id, rng)
                series = (
                    dataset[dataset["sku_id"] == sku_id]
                    .sort_values("day_index")["delay_days"]
                    .reset_index(drop=True)
                )
                forecast = model.forecast_next(series)

                severity = forecast["severity"]
                if severity != "info" and last_emitted_severity.get(sku_id) != severity:
                    sku = get_sku(sku_id) or {"name": sku_id}
                    confidence = confidence_from_interval_width(
                        forecast["confidence_interval"], forecast["forecast_delay_days"]
                    )
                    title = (
                        f"{sku_id} delay forecast crosses {severity} threshold"
                        if severity == "critical"
                        else f"Delay-risk forecast elevated for {sku_id}"
                    )
                    threshold_days = forecast[f"{severity}_threshold_days"]
                    description = (
                        f"Forecast model now predicts {forecast['forecast_delay_days']} days "
                        f"of delay for {sku['name']} ({sku_id}) "
                        f"[80% CI: {forecast['confidence_interval'][0]}-"
                        f"{forecast['confidence_interval'][1]} days], crossing the "
                        f"{severity} threshold of {threshold_days} days."
                    )
                    lane_id = sku.get("lane_id")
                    macro_signal = get_latest_signal(lane_id) if lane_id else None
                    if macro_signal:
                        facility_name = next(
                            (f["name"] for f in FACILITIES if f["id"] == sku.get("facility_id")),
                            sku.get("facility_id", "the destination facility"),
                        )
                        description += (
                            f" Consistent with an active NWS {macro_signal.event_type} near "
                            f"{facility_name}: \"{macro_signal.headline}\"."
                        )
                    event = RiskEventCreate(
                        source_pillar="forecasting",
                        entity_type="sku",
                        entity_id=sku_id,
                        entity_name=sku["name"],
                        severity=severity,
                        title=title,
                        description=description,
                        confidence=confidence,
                        raw_payload=forecast,
                    )
                    await event_bus.publish(event)
                    logger.info("published forecasting risk event: %s", event.title)

                last_emitted_severity[sku_id] = severity

            pillar_status_tracker.set("forecasting", "online", "monitoring shipments and inventory")
        except Exception:
            logger.exception("forecasting pillar loop iteration failed")
            pillar_status_tracker.set("forecasting", "online", "last check failed, retrying")

        await asyncio.sleep(settings.forecasting_check_interval_seconds)
