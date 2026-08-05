import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { PillarStatusStrip } from "../src/components/PillarStatus";
import type { PillarStatus } from "../src/types/events";

const makeStatus = (overrides: Partial<PillarStatus>): PillarStatus => ({
  name: "vision",
  state: "online",
  detail: "",
  updated_at: 0,
  ...overrides,
});

function renderStrip(statuses: PillarStatus[]) {
  return render(
    <MemoryRouter>
      <PillarStatusStrip statuses={statuses} />
    </MemoryRouter>,
  );
}

describe("PillarStatusStrip", () => {
  it("renders the 4 customer-facing pillar cards, even with partial data", () => {
    renderStrip([makeStatus({ name: "vision", state: "online" })]);
    expect(screen.getByText("Facility Monitoring")).toBeInTheDocument();
    expect(screen.getByText("News Monitoring")).toBeInTheDocument();
    expect(screen.getByText("Delay Forecasting")).toBeInTheDocument();
    expect(screen.getByText("Copilot")).toBeInTheDocument();
  });

  it("does not render Data Infra - it's internal plumbing, not customer-facing", () => {
    renderStrip([makeStatus({ name: "data_infra", state: "online" })]);
    expect(screen.queryByText("Data Infra")).not.toBeInTheDocument();
  });

  it("shows missing pillars as offline rather than omitting them", () => {
    renderStrip([]);
    const offlineLabels = screen.getAllByText("Offline");
    expect(offlineLabels).toHaveLength(4);
  });

  it("reflects a processing state", () => {
    renderStrip([makeStatus({ name: "nlp", state: "processing", detail: "polling RSS feeds" })]);
    expect(screen.getByText("Processing")).toBeInTheDocument();
    expect(screen.getByText("polling RSS feeds")).toBeInTheDocument();
  });

  it("links each card to its dedicated pillar page", () => {
    renderStrip([]);
    expect(screen.getByText("Facility Monitoring").closest("a")).toHaveAttribute("href", "/pillars/vision");
    expect(screen.getByText("News Monitoring").closest("a")).toHaveAttribute("href", "/pillars/nlp");
    expect(screen.getByText("Delay Forecasting").closest("a")).toHaveAttribute("href", "/pillars/forecasting");
    expect(screen.getByText("Copilot").closest("a")).toHaveAttribute("href", "/agent");
  });
});
