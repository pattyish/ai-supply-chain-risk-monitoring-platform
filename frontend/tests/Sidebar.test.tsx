import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../src/state/LiveDataContext", () => ({
  useLiveData: () => ({ pillars: [] }),
}));

import { Sidebar } from "../src/components/Sidebar";

function renderSidebar() {
  return render(
    <MemoryRouter>
      <Sidebar />
    </MemoryRouter>,
  );
}

describe("Sidebar", () => {
  it("renders the SupplyGuard wordmark", () => {
    renderSidebar();
    expect(screen.getByText("SupplyGuard")).toBeInTheDocument();
  });

  it("groups supply-chain nav items under a labeled section", () => {
    renderSidebar();
    expect(screen.getByText("Supply Chain")).toBeInTheDocument();
    expect(screen.getByText("Suppliers").closest("a")).toHaveAttribute("href", "/suppliers");
    expect(screen.getByText("Components").closest("a")).toHaveAttribute("href", "/components");
    expect(screen.getByText("Purchase Orders").closest("a")).toHaveAttribute("href", "/purchase-orders");
    expect(screen.getByText("Shipments").closest("a")).toHaveAttribute("href", "/shipments");
    expect(screen.getByText("Inventory").closest("a")).toHaveAttribute("href", "/inventory");
    expect(screen.getByText("Production").closest("a")).toHaveAttribute("href", "/production");
  });

  it("links Risk Cases at the top level", () => {
    renderSidebar();
    expect(screen.getByText("Risk Cases").closest("a")).toHaveAttribute("href", "/cases");
  });

  it("groups intelligence pillar pages under a labeled section", () => {
    renderSidebar();
    expect(screen.getByText("Intelligence")).toBeInTheDocument();
    expect(screen.getByText("Facility Monitoring").closest("a")).toHaveAttribute("href", "/pillars/vision");
    expect(screen.getByText("News Monitoring").closest("a")).toHaveAttribute("href", "/pillars/nlp");
    expect(screen.getByText("Delay Forecasting").closest("a")).toHaveAttribute("href", "/pillars/forecasting");
  });

  it("renames the agent nav item to Copilot but keeps the /agent route", () => {
    renderSidebar();
    expect(screen.getByText("Copilot").closest("a")).toHaveAttribute("href", "/agent");
  });

  it("groups Users under an Administration section", () => {
    renderSidebar();
    expect(screen.getByText("Administration")).toBeInTheDocument();
    expect(screen.getByText("Users").closest("a")).toHaveAttribute("href", "/admin/users");
  });
});
