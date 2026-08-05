import type { ColumnDef } from "@tanstack/react-table";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { DataTable } from "../src/components/DataTable";

interface Row {
  id: number;
  name: string;
  amount: number;
}

const columns: ColumnDef<Row>[] = [
  { accessorKey: "name", header: "Name" },
  { accessorKey: "amount", header: "Amount" },
];

const rows: Row[] = [
  { id: 1, name: "Bravo", amount: 10 },
  { id: 2, name: "Alpha", amount: 20 },
];

describe("DataTable", () => {
  it("shows the empty message when there is no data", () => {
    render(<DataTable data={[]} columns={columns} emptyMessage="Nothing here." />);
    expect(screen.getByText("Nothing here.")).toBeInTheDocument();
  });

  it("renders every row's cells", () => {
    render(<DataTable data={rows} columns={columns} />);
    expect(screen.getByText("Bravo")).toBeInTheDocument();
    expect(screen.getByText("Alpha")).toBeInTheDocument();
    expect(screen.getByText("10")).toBeInTheDocument();
  });

  it("calls onRowClick with the row's original data", () => {
    const onRowClick = vi.fn();
    render(<DataTable data={rows} columns={columns} onRowClick={onRowClick} />);
    fireEvent.click(screen.getByText("Bravo").closest("tr")!);
    expect(onRowClick).toHaveBeenCalledWith(rows[0]);
  });

  it("sorts rows when a column header is clicked", () => {
    render(<DataTable data={rows} columns={columns} />);
    fireEvent.click(screen.getByText("Name"));
    const cells = screen.getAllByRole("cell").map((c) => c.textContent);
    // Sorted ascending by name, "Alpha" should now come before "Bravo".
    expect(cells.indexOf("Alpha")).toBeLessThan(cells.indexOf("Bravo"));
  });
});
