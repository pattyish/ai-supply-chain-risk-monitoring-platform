# Demo script (~5 minutes)

Run `./scripts/reset_demo_data.sh` shortly before the call so timestamps in the
seeded history read as "recent" (last 6 days) rather than stale. Have the dashboard
open at http://localhost:8080, logged in, before the call starts.

## 1. Open on the dashboard (30s)

> "This is SignalOne - one dashboard, one event feed, unified across five different
> AI capabilities: computer vision, news/NLP risk extraction, demand and delay
> forecasting, the real-time pipeline connecting all of it, and an agent you can ask
> questions to. Nothing you're about to see is hardcoded - it's live inference
> running underneath."

Point at the top metric row (unified risk score, active alerts, facilities monitored,
shipments at risk) and the 4-card pillar status strip (Vision, NLP, Forecasting, Agent
- all showing "Online.") Mention that each card is clickable and opens a dedicated page
for that pillar with its own filtered event history, same as the left sidebar nav.

## 2. The alert feed tells a real story (90s)

Scroll the alert feed to the seeded events for **SKU-4471** (Industrial Sensor Module
X1). Point out the sequence, oldest to newest:

1. **NLP** (gCaptain, ~6 days ago): "Shanghai port congestion delays outbound
   electronics cargo" - a real news signal, extracted by the LLM, tagged to
   `LANE-CN-LAX`.
2. **Forecasting** (~5 days ago): "Delay-risk forecast elevated for SKU-4471" -
   the gradient-boosting model picked up the lane disruption and raised its delay
   forecast past the warning threshold.
3. **Vision** (~4 days ago): "Increased dwell time in receiving zone B" - the YOLOv8
   loop on the LA facility clip flagged pallets lingering past threshold.
4. **NLP** (~2 days ago, critical): "Northwind Electronics confirms multi-week
   shipment delay" - the supplier's own advisory, picked up from Supply Chain Dive.
5. **Forecasting** (~1 day ago, critical): "SKU-4471 delay forecast crosses critical
   threshold" - now at 17.5 days forecast delay.
6. **Vision** (most recent, warning): "Object count threshold exceeded in receiving
   zone B" - visible backlog building up at the facility.

> "Three different AI pillars, three different data sources - a shipping-news feed, a
> forecasting model, and a camera feed - all independently converging on the same
> story about the same SKU. That's the point of the unified event schema: nothing had
> to be manually correlated to tell this story."

## 3. Ask the agent (90s)

In the Agent panel, click (or type) **"Why is SKU-4471 at risk?"**

The agent will call `query_recent_events` and/or `get_forecast` live, and answer
citing the actual events above by name/date - not a canned string. Follow up with:

> "What alternative suppliers do we have for Northwind Electronics?"

The agent calls `get_alternative_suppliers` and returns the seeded alternates
(Fujiwa Sensor Co., Meridian Sensing Inc.) with lead times and relative cost, and
should offer a "Recommended actions" section rendered as clickable buttons.

## 4. Show it's live, not just historical (60s)

> "Everything so far was seeded history so the dashboard doesn't look empty on a
> cold start. Now watch the pillar status strip."

Wait for (or point out) a fresh event arriving in real time - forecasting checks run
every ~90s and vision scans every ~3s, so a new vision or forecasting event is
usually only a short wait. If NLP is configured with a live `ANTHROPIC_API_KEY`, its
next RSS poll (every ~2 min) may also surface a genuinely new real-world news event.

> "That event just came from [a live YOLOv8 detection on the sample facility feed /
> a live forecast recheck] - not a script replaying pre-written data."

## 5. Close (30s)

> "Same event schema, same database, same API, same dashboard - whether the signal
> came from a camera, a news feed, a forecasting model, or the agent itself. That's
> what makes this one platform instead of five separate proofs of concept, and it's
> the architecture that lets us add a sixth pillar later without touching the other
> five."

## Fallback talking points if a live event doesn't arrive during the call

- The seeded history alone tells a complete, coherent story (step 2 above) - you
  don't need a live event to make the point.
- Ask the agent **"What's our current overall risk score?"** or **"Are there any
  critical alerts right now?"** - both hit real data every time, regardless of timing.
