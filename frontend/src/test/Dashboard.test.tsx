import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../hooks/useAuth";
import Dashboard from "../pages/Dashboard";
import { analyticsService } from "../services/analytics.service";
import type { DashboardSummary } from "../types/api";

vi.mock("../services/analytics.service", () => ({ analyticsService: { dashboard: vi.fn() } }));
const dashboard = vi.mocked(analyticsService.dashboard);

const base: DashboardSummary = {
  financial_year: null, total_allocation_crore: null, total_expenditure_crore: null, unspent_crore: null,
  utilization_pct: null, comparable_pairs: 0, fund_notes: [], fund_by_year: [], regions_covered: 0,
  facilities: { individual_facility_records: 0, aggregate_by_dataset: [] }, active_alerts: 0,
  active_alerts_by_severity: {}, latest_sync: null, datasets_total: 7, datasets_synced: 0,
  api_key_configured: false, contains_sample_data: false,
};

const renderPage = () => render(<MemoryRouter><AuthProvider><Dashboard /></AuthProvider></MemoryRouter>);

describe("Dashboard", () => {
  // No mockClear/mockReset in beforeEach: with vitest 2.1.8 that leaves mocked rejections unhandled.
  // Every test sets its own implementation instead.

  it("shows a loading state first", async () => {
    // Settle the promise at the end: a never-settling mocked promise keeps the vitest worker alive.
    let resolve!: (v: DashboardSummary) => void;
    dashboard.mockImplementation(() => new Promise((r) => { resolve = r; }));
    renderPage();
    expect(screen.getByRole("status")).toHaveTextContent(/loading/i);
    resolve(base);
    expect(await screen.findByText(/no government data has been loaded yet/i)).toBeInTheDocument();
  });

  it("shows an error with retry when the API fails", async () => {
    dashboard.mockImplementation(() => Promise.reject(new Error("Server unavailable")));
    renderPage();
    expect(await screen.findByRole("alert")).toHaveTextContent("Server unavailable");
    expect(screen.getByRole("button", { name: /try again/i })).toBeInTheDocument();
  });

  it("shows an empty state (not fabricated numbers) before any data is synced", async () => {
    dashboard.mockResolvedValue(base);
    renderPage();
    expect(await screen.findByText(/no government data has been loaded yet/i)).toBeInTheDocument();
    expect(screen.getByText(/no data.gov.in API key/i)).toBeInTheDocument();
    expect(screen.queryByText(/₹/)).not.toBeInTheDocument();
  });

  it("renders KPIs from the backend response", async () => {
    dashboard.mockResolvedValue({
      ...base, datasets_synced: 1, comparable_pairs: 8, total_allocation_crore: 73.3, total_expenditure_crore: 57.55,
      unspent_crore: 15.75, utilization_pct: 78.51, regions_covered: 4, active_alerts: 3,
      active_alerts_by_severity: { high: 2, medium: 1 }, latest_sync: { dataset_name: "NHM", at: "2026-10-25T05:00:00" },
      fund_notes: ["Totals use comparable pairs only."],
    });
    renderPage();
    expect(await screen.findByText("₹73.30 Cr")).toBeInTheDocument();
    expect(screen.getByText("78.5%")).toBeInTheDocument();
    expect(screen.getByText("₹15.75 Cr")).toBeInTheDocument();
    expect(screen.getByText("2 high · 1 medium")).toBeInTheDocument();
    expect(screen.getByText("Totals use comparable pairs only.")).toBeInTheDocument();
  });

  it("warns when sample data is present", async () => {
    dashboard.mockResolvedValue({ ...base, datasets_synced: 1, contains_sample_data: true });
    renderPage();
    expect(await screen.findByText(/sample data present/i)).toBeInTheDocument();
  });
});
