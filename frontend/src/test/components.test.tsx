import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { EmptyState, ErrorState, LoadingState } from "../components/common/States";
import { LoginForm } from "../components/forms/LoginForm";
import { DataTable } from "../components/tables/DataTable";
import { formatCrore, formatDateTime, formatPct } from "../utils/format";

describe("state components", () => {
  it("renders loading, error and empty states accessibly", async () => {
    const retry = vi.fn();
    render(<><LoadingState /><ErrorState message="Boom" onRetry={retry} /><EmptyState title="Nothing here" /></>);
    expect(screen.getByRole("status")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Boom");
    await userEvent.click(screen.getByRole("button", { name: /try again/i }));
    expect(retry).toHaveBeenCalled();
    expect(screen.getByText("Nothing here")).toBeInTheDocument();
  });
});

describe("LoginForm", () => {
  it("validates input before submitting", async () => {
    const submit = vi.fn();
    render(<LoginForm onSubmit={submit} />);
    await userEvent.click(screen.getByRole("button", { name: /sign in/i }));
    expect(await screen.findByText(/enter your email/i)).toBeInTheDocument();
    expect(submit).not.toHaveBeenCalled();
  });

  it("submits valid credentials and shows server errors", async () => {
    const submit = vi.fn().mockRejectedValue(new Error("Invalid email or password"));
    render(<LoginForm onSubmit={submit} />);
    await userEvent.type(screen.getByLabelText(/email/i), "admin@example.org");
    await userEvent.type(screen.getByLabelText(/password/i), "secret-password");
    await userEvent.click(screen.getByRole("button", { name: /sign in/i }));
    expect(submit).toHaveBeenCalledWith({ email: "admin@example.org", password: "secret-password" });
    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid email or password");
  });
});

describe("DataTable", () => {
  it("sorts numerically and keeps missing values last", async () => {
    const rows = [{ n: "A", v: 5 }, { n: "B", v: null }, { n: "C", v: 20 }];
    render(<DataTable caption="t" rows={rows} rowKey={(r) => r.n}
                      columns={[{ key: "n", header: "Name" }, { key: "v", header: "Value", numeric: true }]} />);
    await userEvent.click(screen.getByRole("button", { name: /value/i }));
    const names = () => screen.getAllByRole("row").slice(1).map((r) => r.firstChild?.textContent);
    expect(names()).toEqual(["A", "C", "B"]);
    await userEvent.click(screen.getByRole("button", { name: /value/i }));
    expect(names()).toEqual(["C", "A", "B"]);
  });
});

describe("formatting", () => {
  it("formats Indian currency and missing values", () => {
    expect(formatCrore(123456.5)).toBe("₹1,23,456.50 Cr");
    expect(formatCrore(null)).toBe("—");
    expect(formatPct(78.512)).toBe("78.5%");
    expect(formatPct(undefined)).toBe("—");
    expect(formatDateTime(null)).toBe("—");
  });
});
