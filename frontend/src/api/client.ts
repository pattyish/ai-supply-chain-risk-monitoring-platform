import type {
  AgentAskResponse,
  EntityType,
  Metrics,
  PillarStatus,
  RiskEvent,
  Severity,
  SourcePillar,
  WsMessage,
} from "../types/events";
import type {
  CaseStatus,
  OutcomeStatus,
  OutcomeSummary,
  RecommendationStatus,
  RiskCaseDetail,
  RiskCaseSummary,
  UserSummary,
} from "../types/cases";
import type {
  ComponentDetail,
  ComponentSummary,
  InventoryItemOut,
  ProductionOrderDetail,
  ProductionOrderSummary,
  PurchaseOrderDetail,
  PurchaseOrderSummary,
  ShipmentDetail,
  ShipmentSummary,
  SupplierDetail,
  SupplierSummary,
} from "../types/supplyChain";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";
const WS_BASE_URL = API_BASE_URL.replace(/^http/, "ws");
const TOKEN_STORAGE_KEY = "signalone_token";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function clearStoredToken(): void {
  localStorage.removeItem(TOKEN_STORAGE_KEY);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getStoredToken();
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init?.headers ?? {}),
    },
  });

  if (response.status === 401) {
    clearStoredToken();
    throw new Error("Session expired - please log in again.");
  }
  if (!response.ok) {
    const body = await response.text();
    throw new Error(`Request to ${path} failed (${response.status}): ${body}`);
  }
  return response.json() as Promise<T>;
}

/** Generic GET helper for the many read-only supply-chain resource types. */
function apiGet<T>(path: string, query?: Record<string, string | number | undefined>): Promise<T> {
  const params = new URLSearchParams();
  Object.entries(query ?? {}).forEach(([key, value]) => {
    if (value !== undefined) params.set(key, String(value));
  });
  const qs = params.toString();
  return request<T>(`${path}${qs ? `?${qs}` : ""}`);
}

export async function login(email: string, password: string): Promise<string> {
  const response = await fetch(`${API_BASE_URL}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!response.ok) {
    throw new Error(response.status === 401 ? "Invalid email or password." : `Login request failed (${response.status}).`);
  }
  const { token } = (await response.json()) as { token: string };
  localStorage.setItem(TOKEN_STORAGE_KEY, token);
  return token;
}

export function getMe(): Promise<UserSummary> {
  return request<UserSummary>("/auth/me");
}

export function getMetrics(): Promise<Metrics> {
  return request<Metrics>("/metrics");
}

export function getPillarStatuses(): Promise<PillarStatus[]> {
  return request<PillarStatus[]>("/metrics/pillars");
}

export interface EventsQuery {
  source_pillar?: SourcePillar;
  entity_type?: EntityType;
  severity?: Severity;
  entity_id?: string;
  limit?: number;
}

export function getEvents(query: EventsQuery = {}): Promise<RiskEvent[]> {
  return apiGet<RiskEvent[]>("/events", query as Record<string, string | number | undefined>);
}

export function askAgent(question: string, caseNumber?: string): Promise<AgentAskResponse> {
  return request<AgentAskResponse>("/agent/ask", {
    method: "POST",
    body: JSON.stringify({ question, case_number: caseNumber ?? null }),
  });
}

export function connectLiveSocket(onMessage: (msg: WsMessage) => void): WebSocket | null {
  const token = getStoredToken();
  if (!token) return null;

  const ws = new WebSocket(`${WS_BASE_URL}/ws/live?token=${encodeURIComponent(token)}`);
  ws.onmessage = (event) => {
    try {
      onMessage(JSON.parse(event.data) as WsMessage);
    } catch {
      // ignore malformed frames
    }
  };
  return ws;
}

// --- Supply chain ---

export function getSuppliers(): Promise<SupplierSummary[]> {
  return apiGet<SupplierSummary[]>("/suppliers");
}

export function getSupplier(id: number | string): Promise<SupplierDetail> {
  return request<SupplierDetail>(`/suppliers/${id}`);
}

export function getComponents(): Promise<ComponentSummary[]> {
  return apiGet<ComponentSummary[]>("/components");
}

export function getComponent(id: number | string): Promise<ComponentDetail> {
  return request<ComponentDetail>(`/components/${id}`);
}

export function getPurchaseOrders(): Promise<PurchaseOrderSummary[]> {
  return apiGet<PurchaseOrderSummary[]>("/purchase-orders");
}

export function getPurchaseOrder(id: number | string): Promise<PurchaseOrderDetail> {
  return request<PurchaseOrderDetail>(`/purchase-orders/${id}`);
}

export function getShipments(): Promise<ShipmentSummary[]> {
  return apiGet<ShipmentSummary[]>("/shipments");
}

export function getShipment(id: number | string): Promise<ShipmentDetail> {
  return request<ShipmentDetail>(`/shipments/${id}`);
}

export function getInventory(): Promise<InventoryItemOut[]> {
  return apiGet<InventoryItemOut[]>("/inventory");
}

export function getProductionOrders(): Promise<ProductionOrderSummary[]> {
  return apiGet<ProductionOrderSummary[]>("/production-orders");
}

export function getProductionOrder(id: number | string): Promise<ProductionOrderDetail> {
  return request<ProductionOrderDetail>(`/production-orders/${id}`);
}

export function getUsers(): Promise<UserSummary[]> {
  return apiGet<UserSummary[]>("/users");
}

// --- Risk cases ---

export interface CasesQuery {
  status?: CaseStatus;
  severity?: Severity;
  owner_user_id?: number;
}

export function getCases(query: CasesQuery = {}): Promise<RiskCaseSummary[]> {
  return apiGet<RiskCaseSummary[]>("/cases", query as Record<string, string | number | undefined>);
}

export function getCase(id: number | string): Promise<RiskCaseDetail> {
  return request<RiskCaseDetail>(`/cases/${id}`);
}

export function updateCase(
  id: number | string,
  patch: {
    status?: CaseStatus;
    owner_user_id?: number;
    outcome_status?: OutcomeStatus;
    outcome_notes?: string;
  },
): Promise<RiskCaseDetail> {
  return request<RiskCaseDetail>(`/cases/${id}`, { method: "PATCH", body: JSON.stringify(patch) });
}

export function getOutcomesSummary(): Promise<OutcomeSummary> {
  return request<OutcomeSummary>("/cases/outcomes/summary");
}

export function selectRecommendation(
  caseId: number | string,
  recommendationId: number,
  status: RecommendationStatus,
) {
  return request(`/cases/${caseId}/recommendations/${recommendationId}`, {
    method: "POST",
    body: JSON.stringify({ status }),
  });
}
