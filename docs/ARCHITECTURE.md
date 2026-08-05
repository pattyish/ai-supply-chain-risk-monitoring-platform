# Architecture

## The single most important decision: one event schema

Every signal produced anywhere in SignalOne - a YOLO detection rule firing, an LLM
judging a news article risk-relevant, a forecasting model crossing a threshold, or the
agent making a recommendation - is represented as exactly one shape:

```python
# backend/app/core/event_schema.py
class RiskEvent(BaseModel):
    id: str
    source_pillar: Literal["vision", "nlp", "forecasting", "agent"]
    entity_type: Literal["facility", "supplier", "shipment", "sku", "lane"]
    entity_id: str
    entity_name: str
    severity: Literal["info", "warning", "critical"]
    title: str
    description: str
    confidence: float
    raw_payload: dict
    created_at: datetime
```

There is no per-pillar schema, no per-pillar table, and no per-pillar API. Vision
anomalies, NLP-extracted risks, forecasting threshold breaches, and agent
recommendations all land in the same `risk_events` table
(`backend/app/models/orm.py`), via the same ingestion path (`event_bus.publish(...)`,
`backend/app/core/event_bus.py`). The frontend's alert feed, the `/metrics` endpoint's
risk score, and the agent's retrieval tool all read from that same table.

This is deliberate: it's what makes SignalOne "one platform" instead of five
disconnected demos glued together at the UI layer. A new pillar (or a v2 of an
existing one) extends this schema via `entity_type` and `raw_payload` - it never
introduces a parallel data model.

## Data flow

```
 ┌────────────┐   ┌────────────┐   ┌───────────────┐
 │   Vision   │   │    NLP     │   │  Forecasting  │
 │ (YOLOv8n   │   │ (RSS +     │   │ (gradient      │
 │  on loop)  │   │  LLM       │   │  boosting on   │
 │            │   │  extract)  │   │  synthetic ts) │
 └─────┬──────┘   └─────┬──────┘   └──────┬────────┘
       │  RiskEventCreate│                 │
       └────────┬────────┴────────┬────────┘
                ▼                 ▼
          ┌─────────────────────────────┐
          │   Event Bus (asyncio.Queue)  │◄──── Agent recommendations
          │  - persists to risk_events   │       also publish here
          │  - broadcasts to WebSocket   │
          └─────────────┬───────────────┘
                         │
        ┌────────────────┼─────────────────┐
        ▼                ▼                 ▼
   /events API      /metrics API      WebSocket /ws/live
        │                │                  │
        └────────────────┴──────────────────┘
                         ▼
                React dashboard (live feed, metrics, pillar status)

   Agent (/agent/ask): retrieval.py pulls relevant recent risk_events rows
   as context, then the Anthropic tool-use loop calls query_recent_events /
   get_forecast / get_alternative_suppliers / get_risk_score against the
   same store and the forecasting model, and answers grounded in real data.
```

## Why these specific simplifications (see also the original scope notes)

- **`asyncio.Queue` + WebSocket broadcast instead of Kafka/Redis Streams.** At demo
  scale (a handful of events per minute, one dashboard), a proper message broker adds
  operational surface area with no benefit. The queue lives in
  `app/core/event_bus.py` and is the entire "real-time infrastructure" pillar.
- **SQLite instead of Postgres.** The ORM models (`app/models/orm.py`) use only
  portable SQLAlchemy types, so swapping `DATABASE_URL` to a Postgres DSN is the only
  change needed to move to Postgres later - no schema rewrite.
- **Pretrained YOLOv8n + two simple, explainable rules** (object-count threshold,
  lingering-in-zone) instead of a custom-trained model. See
  `app/pillars/vision/anomaly_rules.py`.
- **Prompted LLM extraction instead of a custom NER/classifier** for NLP. See
  `app/pillars/nlp/extractor.py` - a strict JSON-only system prompt, no training
  pipeline.
- **Gradient boosting (scikit-learn) instead of a heavier time-series stack** for
  forecasting, with the confidence interval derived from in-sample residual quantiles
  rather than three separately-fit quantile models (see the comment in
  `app/pillars/forecasting/model.py` for why the naive three-quantile-model approach
  was tried and dropped).
- **SQL keyword/recency retrieval instead of a vector DB** for the agent's context
  step (`app/pillars/agent/retrieval.py`). At this data volume a LIKE-based keyword
  match plus a severity/recency fallback is plenty, and the agent still calls real
  tools (`app/pillars/agent/tools.py`) against the live store rather than relying
  solely on retrieved context - so it isn't limited by retrieval quality alone.
- **A single hardcoded demo login** (`app/core/auth.py`) rather than a user/tenant
  system - this is a pilot build for live customer demos, not multi-tenant SaaS.

## Pillar status vs. event severity

Two different concepts are easy to conflate:

- **Pillar status** (`app/core/pillar_status.py`, `GET /metrics/pillars`) - is a given
  pillar's background loop currently online/processing/offline? This drives the 5
  status cards in the dashboard.
- **Event severity** (`info`/`warning`/`critical` on a `RiskEvent`) - how serious is a
  specific signal? This drives the alert feed's color coding and the unified risk
  score (`app/core/risk_score.py`).

A pillar can be fully "online" while producing only `info`-severity events, and a
pillar that's temporarily "offline" (e.g. NLP without an API key) doesn't affect the
severity of events already in the store.
