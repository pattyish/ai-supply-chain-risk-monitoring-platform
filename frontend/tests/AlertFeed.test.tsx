import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { AlertFeed } from "../src/components/AlertFeed";
import type { RiskEvent } from "../src/types/events";

const makeEvent = (overrides: Partial<RiskEvent>): RiskEvent => ({
  id: "evt-1",
  source_pillar: "forecasting",
  entity_type: "sku",
  entity_id: "SKU-4471",
  entity_name: "Industrial Sensor Module X1",
  severity: "warning",
  title: "Delay-risk forecast elevated for SKU-4471",
  description: "Forecast crossed the warning threshold.",
  confidence: 0.8,
  raw_payload: {},
  created_at: "2026-07-29T17:08:54.947Z",
  ...overrides,
});

describe("AlertFeed", () => {
  it("shows an empty state when there are no events", () => {
    render(<AlertFeed events={[]} />);
    expect(screen.getByText(/waiting for live signal/i)).toBeInTheDocument();
  });

  it("renders each event's title, severity, and source pillar", () => {
    render(
      <AlertFeed
        events={[
          makeEvent({ id: "a", severity: "critical", source_pillar: "nlp", title: "Northwind Electronics confirms multi-week shipment delay" }),
          makeEvent({ id: "b", severity: "info", source_pillar: "vision", title: "Routine loop check: no anomalies detected" }),
        ]}
      />,
    );
    expect(screen.getByText("Northwind Electronics confirms multi-week shipment delay")).toBeInTheDocument();
    expect(screen.getByText("Routine loop check: no anomalies detected")).toBeInTheDocument();
    expect(screen.getByText("critical")).toBeInTheDocument();
    expect(screen.getByText("info")).toBeInTheDocument();
    expect(screen.getByText("News Monitoring")).toBeInTheDocument();
    expect(screen.getByText("Facility Monitoring")).toBeInTheDocument();
  });

  it("tags each event with its entity type and id", () => {
    render(<AlertFeed events={[makeEvent({})]} />);
    expect(screen.getByText("sku:SKU-4471")).toBeInTheDocument();
  });
});
