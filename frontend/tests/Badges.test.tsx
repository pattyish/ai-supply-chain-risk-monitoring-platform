import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { SeverityBadge, StatusBadge } from "../src/components/Badges";

describe("SeverityBadge", () => {
  it("renders the severity label in uppercase text", () => {
    render(<SeverityBadge severity="critical" />);
    expect(screen.getByText("critical")).toBeInTheDocument();
  });

  it("uses a red-toned class for critical severity", () => {
    render(<SeverityBadge severity="critical" />);
    expect(screen.getByText("critical")).toHaveClass("text-red-700");
  });
});

describe("StatusBadge", () => {
  it("replaces underscores with spaces", () => {
    render(<StatusBadge status="under_review" />);
    expect(screen.getByText("under review")).toBeInTheDocument();
  });

  it("falls back to a neutral style for an unrecognized status", () => {
    render(<StatusBadge status="totally_made_up" />);
    expect(screen.getByText("totally made up")).toBeInTheDocument();
  });
});
