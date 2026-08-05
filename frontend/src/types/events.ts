// TS mirror of app/core/event_schema.py:RiskEvent - the ONE unified event
// shape every pillar emits into. Keep this in sync with the backend model.

export type SourcePillar = "vision" | "nlp" | "forecasting" | "agent";
export type EntityType = "facility" | "supplier" | "shipment" | "sku" | "lane";
export type Severity = "info" | "warning" | "critical";

export interface RiskEvent {
  id: string;
  source_pillar: SourcePillar;
  entity_type: EntityType;
  entity_id: string;
  entity_name: string;
  severity: Severity;
  title: string;
  description: string;
  confidence: number;
  raw_payload: Record<string, unknown>;
  created_at: string;
}

export type PillarName = "vision" | "nlp" | "forecasting" | "data_infra" | "agent";
export type PillarState = "online" | "processing" | "offline";

export interface PillarStatus {
  name: PillarName;
  state: PillarState;
  detail: string;
  updated_at: number;
}

export interface Metrics {
  risk_score: number;
  active_alerts: number;
  critical_alerts: number;
  facilities_monitored: number;
  shipments_at_risk: number;
  severity_counts: Record<Severity, number>;
  events_by_pillar: Record<string, number>;
  entities_at_risk: number;
  lookback_hours: number;
  total_events: number;
  bus_last_heartbeat: number | null;
}

export interface AgentAskResponse {
  answer: string;
  recommended_actions: string[];
  tools_used: string[];
  cited_event_ids: string[];
}

export type WsMessage =
  | { type: "risk_event"; data: RiskEvent }
  | { type: "heartbeat"; data: { ts: number } };
