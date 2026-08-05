import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { MetricCard } from "../src/components/MetricCard";

describe("MetricCard", () => {
  it("renders the label and value", () => {
    render(<MetricCard label="Unified Risk Score" value={72} />);
    expect(screen.getByText("Unified Risk Score")).toBeInTheDocument();
    expect(screen.getByText("72")).toBeInTheDocument();
  });

  it("renders optional subtext", () => {
    render(<MetricCard label="Active Alerts" value={3} subtext="2 critical" />);
    expect(screen.getByText("2 critical")).toBeInTheDocument();
  });

  it("applies the critical accent class when specified", () => {
    render(<MetricCard label="Risk" value={95} accent="critical" />);
    expect(screen.getByText("95")).toHaveClass("text-red-500");
  });
});
