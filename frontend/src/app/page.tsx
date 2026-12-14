
"use client";

import RevenueTrends from "./RevenueTrends";
import { useCallback, useEffect, useState } from "react";

type Overview = {
  status: string
  generated_at: string;
  source: string;
  orders: {
    total_orders: number;
    ordering_customers: number;
    recorded_order_revenue: number;
    average_order_value: number;
    status_breakdown: { order_status: string; total: number }[];
  };
  customers: {
    total_customers: number;
    active_customers: number;
    inactive_customers: number;
  };
  notes: string[];
};

const API_URL = "http://127.0.0.1:8000/api/analytics/overview";
const ASSISTANT_URL = "http://127.0.0.1:8000/api/assistant/ask";

const money = (value: number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(value);

const number = (value: number) =>
  new Intl.NumberFormat("en-IN").format(value);

const shortMoney = (value: number) => {
  if (value >= 1_00_00_000)
    return `₹${(value / 1_00_00_000).toFixed(2)}Cr`;
  if (value >= 1_00_000)
    return `₹${(value / 1_00_000).toFixed(2)}L`;
  return money(value);
};

function Panel({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle: string;
  children: React.ReactNode;
}) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-5">
        <h2 className="text-sm font-bold text-slate-900">{title}</h2>
        <p className="mt-1 text-xs text-slate-500">{subtitle}</p>
      </div>
      {children}
    </section>
  );
}

export default function Home() {
  const [data, setData] = useState<Overview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [updatedAt, setUpdatedAt] = useState("");

  // AI Assistant state
  const [assistantQuestion, setAssistantQuestion] = useState("");
  const [assistantAnswer, setAssistantAnswer] = useState("");
  const [assistantLoading, setAssistantLoading] = useState(false);
  const [assistantError, setAssistantError] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const response = await fetch(API_URL, {
        cache: "no-store",
      });

      if (!response.ok) {
        throw new Error(
          `Analytics API returned HTTP ${response.status}`
        );
      }

      const result: Overview = await response.json();

      if (result.status !== "success") {
        throw new Error("The API did not return a successful result.");
      }

      setData(result);
      setUpdatedAt(new Date().toLocaleTimeString("en-IN"));
    } catch {
      setError(
        "Could not load live analytics. Check that FastAPI is running on port 8000 and CORS is configured."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
  void loadData();
}, [loadData]);

  // Ask the backend AI Assistant
  const askAssistant = async (
    event: React.FormEvent<HTMLFormElement>
  ) => {
    event.preventDefault();

    const question = assistantQuestion.trim();

    if (!question || assistantLoading) return;

    setAssistantLoading(true);
    setAssistantError("");
    setAssistantAnswer("");

    try {
      const response = await fetch(ASSISTANT_URL, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ question }),
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof result.detail === "string"
            ? result.detail
            : "Unable to get an answer. Please try again."
        );
      }

      if (typeof result.answer !== "string") {
        throw new Error(
          "The assistant response did not contain an answer."
        );
      }

      setAssistantAnswer(result.answer);
    } catch (err) {
      setAssistantError(
        err instanceof Error
          ? err.message
          : "Could not connect to the assistant. Check that the backend is running."
      );
    } finally {
      setAssistantLoading(false);
    }
  };

  const statuses = data?.orders.status_breakdown ?? [];

  const statusColors: Record<string, string> = {
    Delivered: "#0d9488",
    Shipped: "#6366f1",
    Returned: "#f59e0b",
    Cancelled: "#e11d48",
  };

  const statusTotal = statuses.reduce(
    (sum, item) => sum + item.total,
    0
  );

  const suggestedQuestions = [
    "What is our revenue?",
    "How many customers do we have?",
    "How many orders were returned?",
    "Show order status breakdown",
  ];

  return (
    <main className="min-h-screen bg-[#f5f7fa] text-slate-900">
      <div className="flex min-h-screen">
        <aside className="hidden w-60 shrink-0 flex-col bg-[#17212b] text-slate-300 lg:flex">
          <div className="flex h-[76px] items-center gap-3 border-b border-white/10 px-6">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-teal-400 font-black text-slate-950">
              N
            </div>
            <div>
              <p className="text-base font-bold text-white">
                NovaCart<span className="text-teal-400">.</span>
              </p>
              <p className="text-[10px] text-slate-400">
                BUSINESS INTELLIGENCE
              </p>
            </div>
          </div>

          <div className="px-4 pt-7">
            <p className="mb-3 px-3 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
              Workspace
            </p>

            {[
              ["▦", "Overview", true],
              ["↗", "Sales analytics", false],
              ["♙", "Customers", false],
              ["◇", "Products", false],
              ["▤", "Inventory", false],
              ["↻", "Returns & delivery", false],
            ].map(([icon, label, active]) => (
              <div
                key={String(label)}
                className={`mb-1 flex items-center gap-3 rounded-lg px-3 py-3 text-xs ${
                  active
                    ? "bg-teal-400/10 font-semibold text-teal-300"
                    : "text-slate-400"
                }`}
              >
                <span>{icon}</span>
                {label}
                {active && (
                  <span className="ml-auto h-1.5 w-1.5 rounded-full bg-teal-300" />
                )}
              </div>
            ))}

            <p className="mb-3 mt-8 px-3 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
              Intelligence
            </p>

            {["AI insights", "Forecasting", "Reports"].map((item) => (
              <div
                key={item}
                className="rounded-lg px-3 py-3 text-xs text-slate-400"
              >
                ◈ <span className="ml-3">{item}</span>
              </div>
            ))}
          </div>

          <div className="mt-auto border-t border-white/10 p-5">
            <p className="text-xs font-semibold text-white">
              NovaCart AI
            </p>
            <p className="mt-1 text-[11px] leading-5 text-slate-400">
              Analytics powered by your business data.
            </p>
          </div>
        </aside>

        <div className="min-w-0 flex-1">
          <header className="flex min-h-[76px] items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 sm:px-8">
            <div>
              <p className="text-sm font-bold">Business overview</p>
              <p className="mt-1 text-[11px] text-slate-500">
                Workspace / Overview
              </p>
            </div>

            <div className="flex items-center gap-3">
              <span className="hidden text-[11px] text-slate-500 sm:inline">
                {updatedAt
                  ? `Refreshed ${updatedAt}`
                  : "Connecting to database"}
              </span>

              <button
                onClick={() => void loadData()}
                disabled={loading}
                className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold hover:bg-slate-50 disabled:opacity-50"
              >
                {loading ? "Loading..." : "↻ Refresh"}
              </button>

              <div className="flex h-9 w-9 items-center justify-center rounded-full bg-slate-200 text-xs font-bold">
                NC
              </div>
            </div>
          </header>

          <div className="mx-auto max-w-[1500px] p-4 sm:p-8">
            <div className="mb-7 flex flex-wrap items-end justify-between gap-4">
              <div>
                <p className="text-[10px] font-bold uppercase tracking-[2px] text-teal-700">
                  Executive reporting
                </p>
                <h1 className="mt-2 text-2xl font-bold tracking-tight sm:text-3xl">
                  Business performance
                </h1>
                <p className="mt-2 text-sm text-slate-500">
                  An overview of recorded orders and customer activity.
                </p>
              </div>

              <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-600">
                Data source: <strong>MySQL · novacart_db</strong>
              </div>
            </div>

            {error && (
              <div
                role="alert"
                className="mb-5 rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800"
              >
                <p className="font-semibold">
                  Analytics connection failed
                </p>
                <p className="mt-1">{error}</p>
                <button
                  onClick={() => void loadData()}
                  className="mt-3 rounded-md border border-rose-300 px-3 py-2 text-xs font-semibold"
                >
                  Try again
                </button>
              </div>
            )}

            <div className="mb-6 grid gap-4 sm:grid-cols-2 2xl:grid-cols-4">
              {[
                {
                  label: "Recorded order revenue",
                  value: data
                    ? shortMoney(data.orders.recorded_order_revenue)
                    : "—",
                  detail: "Based on orders.final_amount",
                },
                {
                  label: "Total orders",
                  value: data
                    ? number(data.orders.total_orders)
                    : "—",
                  detail: "All recorded order statuses",
                },
                {
                  label: "Total customers",
                  value: data
                    ? number(data.customers.total_customers)
                    : "—",
                  detail: "Customer records",
                },
                {
                  label: "Average order value",
                  value: data
                    ? money(data.orders.average_order_value)
                    : "—",
                  detail: "Average final order amount",
                },
              ].map((item) => (
                <section
                  key={item.label}
                  className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
                >
                  <p className="text-xs font-medium text-slate-500">
                    {item.label}
                  </p>
                  <p className="mt-4 break-words text-2xl font-bold tracking-tight">
                    {loading && !data ? "…" : item.value}
                  </p>
                  <p className="mt-3 border-t border-slate-100 pt-3 text-[10px] text-slate-500">
                    {item.detail}
                  </p>
                </section>
              ))}
            </div>

            <RevenueTrends />

            {/* NovaCart AI Assistant */}
            <section className="my-6 rounded-xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
              <div className="flex items-start gap-3">
                <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-teal-50 text-xl">
                  ✨
                </div>

                <div>
                  <h2 className="text-base font-bold text-slate-900">
                    NovaCart AI Assistant
                  </h2>
                  <p className="mt-1 text-xs leading-5 text-slate-500">
                    Ask questions about your business data.
                  </p>
                </div>

                <span className="ml-auto rounded-full bg-teal-50 px-2.5 py-1 text-[10px] font-semibold text-teal-700">
                  Data assistant
                </span>
              </div>

              <div className="mt-5 flex flex-wrap gap-2">
                {suggestedQuestions.map((question) => (
                  <button
                    key={question}
                    type="button"
                    onClick={() => {
                      setAssistantQuestion(question);
                      setAssistantError("");
                    }}
                    disabled={assistantLoading}
                    className="rounded-full border border-slate-200 px-3 py-2 text-xs text-slate-600 transition hover:border-teal-400 hover:bg-teal-50 hover:text-teal-800 disabled:opacity-50"
                  >
                    {question}
                  </button>
                ))}
              </div>

              <form
                onSubmit={askAssistant}
                className="mt-4 flex flex-col gap-3 sm:flex-row"
              >
                <input
                  value={assistantQuestion}
                  onChange={(event) =>
                    setAssistantQuestion(event.target.value)
                  }
                  placeholder="Ask a business question..."
                  aria-label="Ask NovaCart AI a business question"
                  className="min-w-0 flex-1 rounded-lg border border-slate-200 px-4 py-3 text-sm outline-none transition focus:border-teal-500 focus:ring-2 focus:ring-teal-100"
                  disabled={assistantLoading}
                />

                <button
                  type="submit"
                  disabled={
                    assistantLoading || !assistantQuestion.trim()
                  }
                  className="rounded-lg bg-[#17212b] px-5 py-3 text-sm font-semibold text-white transition hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {assistantLoading ? "Thinking..." : "Ask AI →"}
                </button>
              </form>

              {assistantLoading && (
                <div
                  role="status"
                  className="mt-4 flex items-center gap-2 text-sm text-slate-500"
                >
                  <span className="h-2 w-2 animate-pulse rounded-full bg-teal-500" />
                  Analysing your business data...
                </div>
              )}

              {assistantError && (
                <div
                  role="alert"
                  className="mt-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700"
                >
                  <p className="font-semibold">
                    Could not get an answer
                  </p>
                  <p className="mt-1">{assistantError}</p>
                </div>
              )}

              {assistantAnswer && (
                <div className="mt-5 rounded-lg border border-teal-100 bg-teal-50/70 p-4">
                  <p className="text-xs font-semibold text-teal-800">
                    NovaCart AI · Answer
                  </p>
                  <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-slate-800">
                    {assistantAnswer}
                  </p>
                </div>
              )}
            </section>

            <div className="mb-6 grid gap-5 xl:grid-cols-[1.25fr_0.75fr]">
              <Panel
                title="Order status"
                subtitle="Live counts returned by the analytics API"
              >
                {!data && loading ? (
                  <p className="py-10 text-sm text-slate-500">
                    Loading order data…
                  </p>
                ) : statuses.length ? (
                  <div className="space-y-5">
                    {statuses.map((item) => {
                      const percent = statusTotal
                        ? (item.total / statusTotal) * 100
                        : 0;

                      const color =
                        statusColors[item.order_status] ?? "#64748b";

                      return (
                        <div key={item.order_status}>
                          <div className="mb-2 flex items-center justify-between gap-3 text-xs">
                            <span className="flex items-center gap-2 font-medium text-slate-700">
                              <span
                                className="h-2.5 w-2.5 rounded-sm"
                                style={{ backgroundColor: color }}
                              />
                              {item.order_status}
                            </span>

                            <span className="font-semibold tabular-nums">
                              {number(item.total)}{" "}
                              <span className="font-normal text-slate-500">
                                ({percent.toFixed(1)}%)
                              </span>
                            </span>
                          </div>

                          <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                            <div
                              className="h-full rounded-full"
                              style={{
                                width: `${percent}%`,
                                backgroundColor: color,
                              }}
                            />
                          </div>
                        </div>
                      );
                    })}

                    <div className="border-t border-slate-100 pt-4 text-xs text-slate-500">
                      Total across returned statuses:{" "}
                      <strong className="text-slate-800">
                        {number(statusTotal)}
                      </strong>
                    </div>
                  </div>
                ) : (
                  <p className="text-sm text-slate-500">
                    No order status records available.
                  </p>
                )}
              </Panel>

              <Panel
                title="Customer activity"
                subtitle="Current customer status in MySQL"
              >
                <div className="mb-6 flex items-end justify-between gap-3">
                  <div>
                    <p className="text-xs text-slate-500">
                      Active customers
                    </p>
                    <p className="mt-2 text-3xl font-bold">
                      {data
                        ? number(data.customers.active_customers)
                        : "—"}
                    </p>
                  </div>

                  <span className="rounded-lg bg-teal-50 px-3 py-2 text-xs font-semibold text-teal-800">
                    {data && data.customers.total_customers
                      ? `${(
                          (data.customers.active_customers /
                            data.customers.total_customers) *
                          100
                        ).toFixed(1)}% active`
                      : "—"}
                  </span>
                </div>

                <div className="mb-5 h-3 overflow-hidden rounded-full bg-slate-100">
                  <div
                    className="h-full rounded-full bg-teal-500"
                    style={{
                      width: `${
                        data && data.customers.total_customers
                          ? (data.customers.active_customers /
                              data.customers.total_customers) *
                            100
                          : 0
                      }%`,
                    }}
                  />
                </div>

                <div className="space-y-3 text-xs">
                  <div className="flex justify-between">
                    <span className="text-slate-500">
                      Inactive customers
                    </span>
                    <strong>
                      {data
                        ? number(data.customers.inactive_customers)
                        : "—"}
                    </strong>
                  </div>

                  <div className="flex justify-between">
                    <span className="text-slate-500">
                      Total customer records
                    </span>
                    <strong>
                      {data
                        ? number(data.customers.total_customers)
                        : "—"}
                    </strong>
                  </div>

                  <div className="flex justify-between">
                    <span className="text-slate-500">
                      Ordering customers
                    </span>
                    <strong>
                      {data
                        ? number(data.orders.ordering_customers)
                        : "—"}
                    </strong>
                  </div>
                </div>
              </Panel>
            </div>

            <Panel
              title="Order status detail"
              subtitle="Database response · refresh to retrieve the latest snapshot"
            >
              <div className="overflow-x-auto">
                <table className="w-full min-w-[420px] text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-[10px] uppercase tracking-wider text-slate-500">
                      <th className="pb-3 pr-4 font-semibold">
                        Order status
                      </th>
                      <th className="pb-3 pr-4 text-right font-semibold">
                        Order count
                      </th>
                      <th className="pb-3 text-right font-semibold">
                        Share of returned statuses
                      </th>
                    </tr>
                  </thead>

                  <tbody>
                    {statuses.map((item) => (
                      <tr
                        key={item.order_status}
                        className="border-b border-slate-100 last:border-0"
                      >
                        <td className="py-4 pr-4 font-medium">
                          {item.order_status}
                        </td>
                        <td className="py-4 pr-4 text-right tabular-nums">
                          {number(item.total)}
                        </td>
                        <td className="py-4 text-right tabular-nums">
                          {statusTotal
                            ? `${(
                                (item.total / statusTotal) *
                                100
                              ).toFixed(2)}%`
                            : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Panel>

            <div className="mt-5 rounded-lg border border-amber-200 bg-amber-50 p-4 text-xs leading-5 text-amber-900">
              <strong>Metric definition:</strong> Revenue is the sum of
              recorded
              <code className="mx-1 rounded bg-amber-100 px-1">
                orders.final_amount
              </code>
              across all order statuses. It is not verified net profit.
              Order-status totals may not sum to all orders if the
              database contains statuses not returned by the current
              breakdown.
            </div>

            <footer className="mt-7 flex flex-wrap justify-between gap-2 text-[10px] text-slate-500">
              <span>NovaCart AI · Business Intelligence</span>
              <span>
                {data
                  ? `API snapshot: ${new Date(
                      data.generated_at
                    ).toLocaleString("en-IN")}`
                  : "Waiting for API data"}
              </span>
            </footer>
          </div>
        </div>
      </div>
    </main>
  );
}
