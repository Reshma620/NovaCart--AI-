
"use client";

import RevenueTrends from "./RevenueTrends";
import { useCallback, useEffect, useState } from "react";

type Overview = {
  status: string;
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

const statusColors: Record<string, string> = {
  Delivered: "#2dd4bf",
  Shipped: "#818cf8",
  Returned: "#fbbf24",
  Cancelled: "#fb7185",
};

function Panel({
  title,
  subtitle,
  icon,
  children,
  className = "",
}: {
  title: string;
  subtitle: string;
  icon: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section
      className={`rounded-2xl border border-slate-200/80 bg-white p-5 shadow-[0_8px_35px_rgba(15,23,42,0.035)] transition-colors dark:border-white/[0.08] dark:bg-[#101827] sm:p-6 ${className}`}
    >
      <div className="mb-6 flex items-start gap-3">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-slate-200 bg-slate-50 text-lg text-slate-700 dark:border-white/[0.08] dark:bg-white/[0.04] dark:text-teal-300">
          {icon}
        </div>
        <div className="min-w-0 flex-1">
          <h2 className="text-sm font-bold tracking-tight text-slate-900 dark:text-white">
            {title}
          </h2>
          <p className="mt-1 text-xs leading-5 text-slate-500 dark:text-slate-400">
            {subtitle}
          </p>
        </div>
        <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-teal-500" />
      </div>
      {children}
    </section>
  );
}

function MetricCard({
  label,
  value,
  detail,
  icon,
  accent,
  index,
}: {
  label: string;
  value: string;
  detail: string;
  icon: string;
  accent: string;
  index: string;
}) {
  return (
    <section className="group relative overflow-hidden rounded-2xl border border-slate-200/80 bg-white p-5 transition-all duration-300 hover:-translate-y-1 hover:border-teal-400/50 hover:shadow-[0_16px_40px_rgba(20,184,166,0.09)] dark:border-white/[0.08] dark:bg-[#101827] dark:hover:border-teal-400/30">
      <div
        className={`absolute left-0 top-0 h-full w-[3px] ${accent}`}
      />

      <div
        className={`pointer-events-none absolute -right-10 -top-10 h-28 w-28 rounded-full opacity-[0.08] blur-2xl transition-opacity group-hover:opacity-20 ${accent}`}
      />

      <div className="relative flex items-start justify-between gap-3">
        <div>
          <p className="text-[10px] font-bold uppercase tracking-[1.4px] text-slate-500 dark:text-slate-400">
            {label}
          </p>
          <p className="mt-4 break-words text-2xl font-bold tracking-[-0.045em] text-slate-950 dark:text-white sm:text-[30px]">
            {value}
          </p>
        </div>

        <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-slate-200 bg-slate-50 text-xl text-slate-700 transition-all group-hover:border-teal-400/30 group-hover:bg-teal-50 group-hover:text-teal-700 dark:border-white/[0.08] dark:bg-white/[0.04] dark:text-teal-300 dark:group-hover:bg-teal-400/10">
          {icon}
        </div>
      </div>

      <div className="relative mt-5 flex items-center justify-between gap-2 border-t border-slate-100 pt-3 dark:border-white/[0.07]">
        <p className="text-[10px] leading-5 text-slate-500 dark:text-slate-400">
          {detail}
        </p>
        <span className="text-[9px] font-bold tracking-wider text-slate-400 dark:text-slate-600">
          {index}
        </span>
      </div>
    </section>
  );
}

export default function Home() {
  const [data, setData] = useState<Overview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [updatedAt, setUpdatedAt] = useState("");

  const [theme, setTheme] = useState<"light" | "dark">("dark");
  const [themeReady, setThemeReady] = useState(false);

  const [assistantQuestion, setAssistantQuestion] = useState("");
  const [assistantAnswer, setAssistantAnswer] = useState("");
  const [assistantLoading, setAssistantLoading] = useState(false);
  const [assistantError, setAssistantError] = useState("");

  useEffect(() => {
    let initialTheme: "light" | "dark" = "dark";

    try {
      const savedTheme = localStorage.getItem("novacart-theme");

      if (savedTheme === "light" || savedTheme === "dark") {
        initialTheme = savedTheme;
      }
    } catch {
      // Use dark mode when browser storage is unavailable.
    }

    setTheme(initialTheme);
    document.documentElement.dataset.theme = initialTheme;
    document.documentElement.classList.toggle(
      "dark",
      initialTheme === "dark"
    );
    setThemeReady(true);
  }, []);

  const toggleTheme = () => {
    const nextTheme = theme === "dark" ? "light" : "dark";

    setTheme(nextTheme);
    document.documentElement.dataset.theme = nextTheme;
    document.documentElement.classList.toggle(
      "dark",
      nextTheme === "dark"
    );

    try {
      localStorage.setItem("novacart-theme", nextTheme);
    } catch {
      // Theme remains active for the current session.
    }
  };

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const response = await fetch(API_URL, {
        cache: "no-store",
      });

      if (!response.ok) {
        throw new Error(`Analytics API returned HTTP ${response.status}`);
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

  const statusTotal = statuses.reduce(
    (sum, item) => sum + item.total,
    0
  );

  const activePercent =
    data && data.customers.total_customers > 0
      ? (data.customers.active_customers /
          data.customers.total_customers) *
        100
      : 0;

  const suggestedQuestions = [
    "What is our revenue?",
    "How many customers do we have?",
    "How many orders were returned?",
    "Show order status breakdown",
  ];

  const metrics = [
    {
      label: "Recorded revenue",
      value: data
        ? shortMoney(data.orders.recorded_order_revenue)
        : "—",
      detail: "Recorded order final amounts",
      icon: "₹",
      accent: "bg-teal-400",
    },
    {
      label: "Total orders",
      value: data ? number(data.orders.total_orders) : "—",
      detail: "Orders in the database",
      icon: "▤",
      accent: "bg-indigo-400",
    },
    {
      label: "Total customers",
      value: data ? number(data.customers.total_customers) : "—",
      detail: "Customer records",
      icon: "♙",
      accent: "bg-sky-400",
    },
    {
      label: "Average order value",
      value: data
        ? money(data.orders.average_order_value)
        : "—",
      detail: "Average recorded order amount",
      icon: "↗",
      accent: "bg-violet-400",
    },
  ];

  return (
    <main className="min-h-screen bg-[#f4f6fb] text-slate-900 selection:bg-teal-300/30 dark:bg-[#080d18] dark:text-slate-100">
      <div className="flex min-h-screen">
        {/* SIDEBAR */}
        <aside className="hidden w-[250px] shrink-0 flex-col border-r border-white/[0.07] bg-[#0b1120] text-slate-300 lg:flex">
          <div className="flex h-[86px] items-center gap-3 border-b border-white/[0.07] px-6">
            <div className="relative flex h-11 w-11 items-center justify-center rounded-[14px] bg-gradient-to-br from-teal-300 via-cyan-400 to-blue-500 text-xl font-black text-[#07111f] shadow-[0_0_28px_rgba(45,212,191,0.22)]">
              N
              <span className="absolute -right-1 -top-1 h-3 w-3 rounded-full border-2 border-[#0b1120] bg-teal-300" />
            </div>

            <div>
              <p className="text-[17px] font-bold tracking-[-0.6px] text-white">
                NovaCart <span className="text-teal-300">AI</span>
              </p>
              <p className="mt-1 text-[9px] font-semibold tracking-[2.2px] text-slate-500">
                INTELLIGENCE PLATFORM
              </p>
            </div>
          </div>

          <div className="px-4 pt-7">
            <p className="mb-3 px-3 text-[9px] font-bold uppercase tracking-[2px] text-slate-500">
              WORKSPACE
            </p>

            <div className="relative mb-1 flex items-center gap-3 overflow-hidden rounded-xl border border-teal-300/15 bg-gradient-to-r from-teal-400/[0.15] to-cyan-400/[0.04] px-3 py-3.5 text-xs font-semibold text-teal-200">
              <span className="absolute bottom-2 left-0 top-2 w-[3px] rounded-r-full bg-teal-300" />
              <span className="ml-1 text-base">▦</span>
              Overview
              <span className="ml-auto h-1.5 w-1.5 rounded-full bg-teal-300 shadow-[0_0_10px_#2dd4bf]" />
            </div>

            {[
              ["↗", "Sales analytics"],
              ["♙", "Customers"],
              ["◇", "Products"],
              ["▤", "Inventory"],
              ["↻", "Returns & delivery"],
            ].map(([icon, label]) => (
              <div
                key={label}
                title="This page is not connected yet"
                className="mb-1 flex cursor-default items-center gap-3 rounded-xl px-3 py-3 text-xs text-slate-400 transition-colors hover:bg-white/[0.04] hover:text-white"
              >
                <span className="w-4 text-center text-sm text-slate-500">
                  {icon}
                </span>
                {label}
              </div>
            ))}

            <p className="mb-3 mt-9 px-3 text-[9px] font-bold uppercase tracking-[2px] text-slate-500">
              INTELLIGENCE
            </p>

            {[
              ["✧", "AI insights"],
              ["⌁", "Forecasting"],
              ["▧", "Reports"],
            ].map(([icon, label]) => (
              <div
                key={label}
                title="This feature page is not connected yet"
                className="mb-1 flex cursor-default items-center gap-3 rounded-xl px-3 py-3 text-xs text-slate-400 transition-colors hover:bg-white/[0.04] hover:text-white"
              >
                <span className="w-4 text-center text-sm text-slate-500">
                  {icon}
                </span>
                {label}
                <span className="ml-auto rounded-md border border-white/[0.06] px-1.5 py-1 text-[8px] font-bold tracking-wider text-slate-600">
                  SOON
                </span>
              </div>
            ))}
          </div>

          <div className="mt-auto p-4">
            <div className="relative overflow-hidden rounded-2xl border border-teal-400/15 bg-gradient-to-br from-[#132b36] via-[#101b2c] to-[#111525] p-4">
              <div className="pointer-events-none absolute -right-8 -top-8 h-24 w-24 rounded-full bg-teal-400/10 blur-2xl" />

              <div className="relative flex items-center gap-2">
                <span className="relative flex h-2 w-2">
                  <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-teal-400 opacity-50" />
                  <span className="relative inline-flex h-2 w-2 rounded-full bg-teal-300" />
                </span>
                <p className="text-[11px] font-semibold text-slate-100">
                  Data connection
                </p>
              </div>

              <p className="relative mt-2 text-[10px] leading-5 text-slate-400">
                {error
                  ? "Waiting for the analytics API to reconnect."
                  : loading && !data
                    ? "Connecting to your analytics workspace."
                    : "Connected to your business analytics API."}
              </p>

              <div className="relative mt-4 flex items-center justify-between border-t border-white/[0.08] pt-3">
                <span className="text-[9px] font-semibold tracking-[1.2px] text-slate-500">
                  DATABASE
                </span>
                <span className="rounded-md border border-teal-400/15 bg-teal-400/[0.08] px-2 py-1 text-[9px] font-bold tracking-wider text-teal-300">
                  MYSQL
                </span>
              </div>
            </div>

            <p className="px-2 pt-5 text-[9px] tracking-wide text-slate-600">
              NOVACART AI · BUSINESS INTELLIGENCE
            </p>
          </div>
        </aside>

        {/* MAIN WORKSPACE */}
        <div className="min-w-0 flex-1">
          {/* TOP BAR */}
          <header className="sticky top-0 z-30 flex min-h-[76px] items-center justify-between gap-3 border-b border-slate-200/80 bg-white/90 px-4 backdrop-blur-2xl dark:border-white/[0.07] dark:bg-[#0b1120]/90 sm:px-7 xl:px-10">
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="h-1.5 w-1.5 rounded-full bg-teal-500 shadow-[0_0_8px_rgba(45,212,191,0.7)]" />
                <p className="truncate text-xs font-bold tracking-tight text-slate-900 dark:text-white sm:text-sm">
                  Executive workspace
                </p>
              </div>
              <p className="mt-1.5 truncate text-[10px] text-slate-500 dark:text-slate-400">
                Workspace / Overview / Business intelligence
              </p>
            </div>

            <div className="flex shrink-0 items-center gap-2 sm:gap-3">
              <div className="hidden text-right xl:block">
                <p className="text-[9px] font-bold uppercase tracking-[1.2px] text-slate-400">
                  LAST REFRESH
                </p>
                <p className="mt-1 text-[10px] font-medium text-slate-600 dark:text-slate-300">
                  {updatedAt || "Waiting for data"}
                </p>
              </div>

              <button
                type="button"
                onClick={toggleTheme}
                disabled={!themeReady}
                aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
                title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-[11px] font-semibold text-slate-700 transition hover:border-teal-400 hover:text-teal-700 disabled:opacity-50 dark:border-white/[0.1] dark:bg-white/[0.04] dark:text-slate-200 dark:hover:border-teal-300/40 dark:hover:text-teal-200"
              >
                {theme === "dark" ? "☀ Light" : "☾ Dark"}
              </button>

              <button
                type="button"
                onClick={() => void loadData()}
                disabled={loading}
                className="rounded-xl bg-slate-950 px-3.5 py-2.5 text-[11px] font-bold text-white shadow-lg shadow-slate-900/10 transition hover:bg-teal-700 disabled:cursor-wait disabled:opacity-50 dark:bg-teal-300 dark:text-[#07111f] dark:shadow-teal-400/10 dark:hover:bg-teal-200 sm:px-4"
              >
                {loading ? "Loading…" : "↻ Refresh"}
              </button>

              <div className="hidden h-9 w-9 items-center justify-center rounded-xl border border-teal-500/20 bg-teal-50 text-[10px] font-black text-teal-800 dark:bg-teal-300/10 dark:text-teal-200 sm:flex">
                NC
              </div>
            </div>
          </header>

          <div className="mx-auto max-w-[1720px] p-4 sm:p-7 xl:p-10">
            {/* PREMIUM HERO */}
            <section className="relative mb-7 overflow-hidden rounded-[24px] border border-slate-200/80 bg-white dark:border-white/[0.08] dark:bg-[#0d1524]">
              <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top_right,rgba(45,212,191,0.13),transparent_43%),radial-gradient(ellipse_at_bottom_left,rgba(99,102,241,0.08),transparent_38%)] dark:bg-[radial-gradient(ellipse_at_top_right,rgba(45,212,191,0.17),transparent_42%),radial-gradient(ellipse_at_bottom_left,rgba(99,102,241,0.12),transparent_38%)]" />

              <div className="pointer-events-none absolute right-10 top-0 hidden h-full w-px bg-gradient-to-b from-transparent via-teal-400/20 to-transparent xl:block" />

              <div className="relative flex flex-col justify-between gap-8 p-6 sm:p-8 xl:flex-row xl:items-center xl:px-10 xl:py-9">
                <div className="max-w-3xl">
                  <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-teal-500/20 bg-teal-50/80 px-3 py-1.5 dark:bg-teal-300/[0.07]">
                    <span className="text-xs text-teal-700 dark:text-teal-300">
                      ✧
                    </span>
                    <span className="text-[9px] font-bold uppercase tracking-[2px] text-teal-800 dark:text-teal-200">
                      Business intelligence platform
                    </span>
                  </div>

                  <h1 className="max-w-2xl text-3xl font-bold leading-[1.12] tracking-[-1.5px] text-slate-950 dark:text-white sm:text-4xl xl:text-[48px]">
                    See your business.
                    <br />
                    <span className="bg-gradient-to-r from-teal-600 via-cyan-500 to-indigo-500 bg-clip-text text-transparent dark:from-teal-300 dark:via-cyan-300 dark:to-indigo-400">
                      Understand the numbers.
                    </span>
                  </h1>

                  <p className="mt-5 max-w-xl text-xs leading-6 text-slate-600 dark:text-slate-400 sm:text-sm sm:leading-7">
                    One workspace for your recorded revenue, order
                    performance, customer activity and AI-assisted
                    business questions.
                  </p>

                  <div className="mt-6 flex flex-wrap items-center gap-3">
                    <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white/70 px-3 py-2 dark:border-white/[0.08] dark:bg-white/[0.03]">
                      <span className="h-1.5 w-1.5 rounded-full bg-teal-500" />
                      <span className="text-[10px] font-semibold text-slate-600 dark:text-slate-300">
                        Live API snapshot
                      </span>
                    </div>
                    <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white/70 px-3 py-2 dark:border-white/[0.08] dark:bg-white/[0.03]">
                      <span className="text-[10px] text-slate-500 dark:text-slate-400">
                        Source
                      </span>
                      <span className="text-[10px] font-bold text-slate-800 dark:text-slate-200">
                        MySQL
                      </span>
                    </div>
                  </div>
                </div>

                <div className="relative w-full max-w-[330px] self-start xl:self-center">
                  <div className="pointer-events-none absolute -inset-4 rounded-full bg-teal-400/[0.07] blur-3xl" />

                  <div className="relative overflow-hidden rounded-2xl border border-slate-200 bg-slate-50/90 p-5 dark:border-white/[0.1] dark:bg-[#111c2c]/90">
                    <div className="flex items-center justify-between gap-3">
                      <div>
                        <p className="text-[9px] font-bold uppercase tracking-[1.8px] text-slate-500 dark:text-slate-400">
                          Workspace status
                        </p>
                        <p className="mt-2 text-sm font-bold text-slate-900 dark:text-white">
                          {error
                            ? "Connection issue"
                            : loading && !data
                              ? "Connecting…"
                              : "Analytics workspace"}
                        </p>
                      </div>

                      <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-teal-500/20 bg-teal-50 text-xl text-teal-700 dark:bg-teal-300/10 dark:text-teal-300">
                        ◈
                      </div>
                    </div>

                    <div className="my-5 h-px bg-slate-200 dark:bg-white/[0.08]" />

                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <p className="text-[9px] font-semibold uppercase tracking-wider text-slate-500">
                          Orders loaded
                        </p>
                        <p className="mt-2 text-xl font-bold tracking-tight text-slate-900 dark:text-white">
                          {data ? number(data.orders.total_orders) : "—"}
                        </p>
                      </div>
                      <div>
                        <p className="text-[9px] font-semibold uppercase tracking-wider text-slate-500">
                          Customers
                        </p>
                        <p className="mt-2 text-xl font-bold tracking-tight text-slate-900 dark:text-white">
                          {data
                            ? number(data.customers.total_customers)
                            : "—"}
                        </p>
                      </div>
                    </div>

                    <div className="mt-5 flex items-center gap-2 border-t border-slate-200 pt-4 dark:border-white/[0.08]">
                      <span
                        className={`h-2 w-2 rounded-full ${
                          error
                            ? "bg-rose-500"
                            : loading && !data
                              ? "bg-amber-400"
                              : "bg-teal-400"
                        }`}
                      />
                      <p className="text-[10px] text-slate-500 dark:text-slate-400">
                        {error
                          ? "Check backend availability"
                          : loading && !data
                            ? "Retrieving analytics data"
                            : "Connected to analytics endpoint"}
                      </p>
                    </div>
                  </div>
                </div>
              </div>
            </section>

            {/* ERROR */}
            {error && (
              <div
                role="alert"
                className="mb-6 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800 dark:border-rose-900/70 dark:bg-rose-950/30 dark:text-rose-200"
              >
                <p className="font-bold">Analytics connection failed</p>
                <p className="mt-1 text-xs leading-5">{error}</p>
                <button
                  type="button"
                  onClick={() => void loadData()}
                  className="mt-3 rounded-lg border border-rose-300 px-3 py-2 text-xs font-semibold transition hover:bg-rose-100 dark:border-rose-800 dark:hover:bg-rose-900/40"
                >
                  Try again
                </button>
              </div>
            )}

            {/* KPI GRID */}
            <div className="mb-9">
              <div className="mb-4 flex items-end justify-between gap-3">
                <div>
                  <p className="text-[9px] font-bold uppercase tracking-[2px] text-teal-700 dark:text-teal-300">
                    Performance snapshot
                  </p>
                  <h2 className="mt-1.5 text-base font-bold tracking-tight text-slate-950 dark:text-white sm:text-lg">
                    Business at a glance
                  </h2>
                </div>
                <span className="text-[9px] font-medium text-slate-500 dark:text-slate-400">
                  {loading && !data ? "Loading data…" : "Based on API data"}
                </span>
              </div>

              <div className="grid gap-4 sm:grid-cols-2 2xl:grid-cols-4">
                {metrics.map((item, index) => (
                  <MetricCard
                    key={item.label}
                    label={item.label}
                    value={loading && !data ? "…" : item.value}
                    detail={item.detail}
                    icon={item.icon}
                    accent={item.accent}
                    index={`0${index + 1}`}
                  />
                ))}
              </div>
            </div>

            {/* REVENUE + AI WORKSPACE */}
            <div className="mb-9 grid items-start gap-5 2xl:grid-cols-[minmax(0,1.35fr)_minmax(360px,0.85fr)]">
              <div className="min-w-0">
                <div className="mb-4">
                  <p className="text-[9px] font-bold uppercase tracking-[2px] text-teal-700 dark:text-teal-300">
                    Analytics
                  </p>
                  <h2 className="mt-1.5 text-base font-bold tracking-tight text-slate-950 dark:text-white sm:text-lg">
                    Revenue performance
                  </h2>
                  <p className="mt-1 text-xs leading-5 text-slate-500 dark:text-slate-400">
                    Explore the revenue trend provided by your existing
                    analytics component.
                  </p>
                </div>

                <div className="min-w-0 overflow-hidden rounded-2xl border border-slate-200/80 bg-white p-2 shadow-[0_8px_35px_rgba(15,23,42,0.035)] dark:border-white/[0.08] dark:bg-[#101827] sm:p-4">
                  <RevenueTrends />
                </div>
              </div>

              {/* AI ASSISTANT */}
              <section className="relative min-w-0 overflow-hidden rounded-2xl border border-teal-500/25 bg-white shadow-[0_12px_45px_rgba(20,184,166,0.05)] dark:border-teal-400/20 dark:bg-[#101827]">
                <div className="pointer-events-none absolute -right-16 -top-16 h-48 w-48 rounded-full bg-teal-400/10 blur-3xl" />
                <div className="pointer-events-none absolute -bottom-16 -left-12 h-40 w-40 rounded-full bg-indigo-500/[0.08] blur-3xl" />

                <div className="relative border-b border-slate-200/80 p-5 dark:border-white/[0.08] sm:p-6">
                  <div className="flex items-start gap-3">
                    <div className="relative flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl border border-teal-500/25 bg-gradient-to-br from-teal-50 to-cyan-100 text-xl text-teal-800 dark:from-teal-300/15 dark:to-cyan-300/[0.06] dark:text-teal-200">
                      ✧
                      <span className="absolute -right-1 -top-1 h-3 w-3 rounded-full border-2 border-white bg-teal-400 dark:border-[#101827]" />
                    </div>

                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <h2 className="text-sm font-bold tracking-tight text-slate-950 dark:text-white">
                          NovaCart AI
                        </h2>
                        <span className="rounded-md border border-teal-500/20 bg-teal-50 px-2 py-1 text-[8px] font-bold uppercase tracking-wider text-teal-800 dark:bg-teal-300/[0.08] dark:text-teal-200">
                          Assistant
                        </span>
                      </div>
                      <p className="mt-1.5 text-[11px] leading-5 text-slate-500 dark:text-slate-400">
                        Ask business questions in natural language.
                      </p>
                    </div>
                  </div>

                  <div className="mt-5 rounded-xl border border-slate-200/80 bg-slate-50/80 p-3.5 dark:border-white/[0.07] dark:bg-[#0b1220]/80">
                    <p className="text-[9px] font-bold uppercase tracking-[1.5px] text-slate-500 dark:text-slate-400">
                      What can I help you explore?
                    </p>
                    <p className="mt-2 text-xs leading-5 text-slate-700 dark:text-slate-300">
                      Revenue, order statuses, customers and other
                      questions supported by your analytics backend.
                    </p>
                  </div>
                </div>

                <div className="relative p-5 sm:p-6">
                  <p className="mb-3 text-[9px] font-bold uppercase tracking-[1.6px] text-slate-500 dark:text-slate-400">
                    Suggested questions
                  </p>

                  <div className="flex flex-wrap gap-2">
                    {suggestedQuestions.map((question) => (
                      <button
                        key={question}
                        type="button"
                        onClick={() => {
                          setAssistantQuestion(question);
                          setAssistantError("");
                        }}
                        disabled={assistantLoading}
                        className="rounded-lg border border-slate-200 bg-white px-2.5 py-2 text-left text-[10px] font-medium leading-4 text-slate-600 transition hover:border-teal-400/60 hover:bg-teal-50 hover:text-teal-800 disabled:opacity-50 dark:border-white/[0.09] dark:bg-white/[0.025] dark:text-slate-300 dark:hover:border-teal-300/40 dark:hover:bg-teal-300/[0.07] dark:hover:text-teal-100"
                      >
                        {question}
                      </button>
                    ))}
                  </div>

                  <form onSubmit={askAssistant} className="mt-5">
                    <label
                      htmlFor="assistant-question"
                      className="mb-2 block text-[10px] font-semibold text-slate-600 dark:text-slate-300"
                    >
                      Your question
                    </label>

                    <textarea
                      id="assistant-question"
                      value={assistantQuestion}
                      onChange={(event) =>
                        setAssistantQuestion(event.target.value)
                      }
                      placeholder="e.g. What is our recorded revenue?"
                      aria-label="Ask NovaCart AI a business question"
                      rows={3}
                      disabled={assistantLoading}
                      className="w-full resize-y rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-3 text-xs leading-5 text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-teal-500 focus:ring-2 focus:ring-teal-500/10 disabled:opacity-60 dark:border-white/[0.1] dark:bg-[#0b1220] dark:text-white dark:placeholder:text-slate-600"
                    />

                    <button
                      type="submit"
                      disabled={
                        assistantLoading || !assistantQuestion.trim()
                      }
                      className="mt-3 flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-teal-500 via-teal-400 to-cyan-400 px-4 py-3.5 text-xs font-bold text-[#07111f] shadow-[0_8px_24px_rgba(45,212,191,0.15)] transition hover:brightness-105 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      {assistantLoading ? (
                        <>
                          <span className="h-3 w-3 animate-spin rounded-full border-2 border-slate-800/30 border-t-slate-900" />
                          Analysing question…
                        </>
                      ) : (
                        <>
                          <span>✧</span>
                          Ask NovaCart AI
                          <span className="ml-auto text-base">→</span>
                        </>
                      )}
                    </button>
                  </form>

                  {assistantError && (
                    <div
                      role="alert"
                      className="mt-4 rounded-xl border border-rose-200 bg-rose-50 p-3.5 text-xs text-rose-800 dark:border-rose-900/70 dark:bg-rose-950/30 dark:text-rose-200"
                    >
                      <p className="font-bold">Unable to get an answer</p>
                      <p className="mt-1 leading-5">{assistantError}</p>
                    </div>
                  )}

                  {assistantLoading && (
                    <div
                      role="status"
                      className="mt-4 flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400"
                    >
                      <span className="h-2 w-2 animate-pulse rounded-full bg-teal-400" />
                      Waiting for the analytics assistant…
                    </div>
                  )}

                  {assistantAnswer && (
                    <div className="mt-5 overflow-hidden rounded-xl border border-teal-500/20 bg-teal-50/60 dark:bg-teal-300/[0.045]">
                      <div className="flex items-center gap-2 border-b border-teal-500/15 px-3.5 py-3">
                        <span className="text-sm text-teal-700 dark:text-teal-300">
                          ✧
                        </span>
                        <p className="text-[10px] font-bold text-teal-900 dark:text-teal-200">
                          Assistant response
                        </p>
                      </div>
                      <p className="whitespace-pre-wrap break-words px-3.5 py-4 text-xs leading-6 text-slate-700 dark:text-slate-200">
                        {assistantAnswer}
                      </p>
                    </div>
                  )}

                  <p className="mt-4 text-[9px] leading-4 text-slate-500 dark:text-slate-500">
                    Answers depend on the data and capabilities exposed by
                    your backend.
                  </p>
                </div>
              </section>
            </div>

            {/* OPERATIONS */}
            <div className="mb-9">
              <div className="mb-4">
                <p className="text-[9px] font-bold uppercase tracking-[2px] text-teal-700 dark:text-teal-300">
                  Business operations
                </p>
                <h2 className="mt-1.5 text-base font-bold tracking-tight text-slate-950 dark:text-white sm:text-lg">
                  Orders & customer activity
                </h2>
                <p className="mt-1 text-xs leading-5 text-slate-500 dark:text-slate-400">
                  A closer look at the counts returned by your analytics
                  API.
                </p>
              </div>

              <div className="grid items-start gap-5 xl:grid-cols-[1.15fr_0.85fr]">
                <Panel
                  title="Order status distribution"
                  subtitle="Each status as a share of the returned status totals"
                  icon="◫"
                >
                  {!data && loading ? (
                    <div className="space-y-6 py-2">
                      {[1, 2, 3, 4].map((item) => (
                        <div key={item} className="animate-pulse">
                          <div className="mb-3 h-3 w-1/3 rounded bg-slate-200 dark:bg-slate-700" />
                          <div className="h-2 rounded-full bg-slate-100 dark:bg-slate-800" />
                        </div>
                      ))}
                    </div>
                  ) : statuses.length ? (
                    <div className="space-y-6">
                      {statuses.map((item) => {
                        const percent = statusTotal
                          ? (item.total / statusTotal) * 100
                          : 0;

                        const color =
                          statusColors[item.order_status] ?? "#64748b";

                        return (
                          <div key={item.order_status}>
                            <div className="mb-2.5 flex items-center justify-between gap-3">
                              <span className="flex items-center gap-2.5 text-xs font-semibold text-slate-700 dark:text-slate-200">
                                <span
                                  className="h-2.5 w-2.5 rounded-[3px]"
                                  style={{ backgroundColor: color }}
                                />
                                {item.order_status}
                              </span>

                              <span className="text-xs font-bold tabular-nums text-slate-800 dark:text-slate-200">
                                {number(item.total)}
                                <span className="ml-2 font-normal text-slate-500 dark:text-slate-400">
                                  {percent.toFixed(1)}%
                                </span>
                              </span>
                            </div>

                            <div className="h-2.5 overflow-hidden rounded-full bg-slate-100 dark:bg-white/[0.06]">
                              <div
                                className="h-full rounded-full transition-all duration-700"
                                style={{
                                  width: `${percent}%`,
                                  backgroundColor: color,
                                }}
                              />
                            </div>
                          </div>
                        );
                      })}

                      <div className="flex items-center justify-between gap-3 border-t border-slate-100 pt-4 dark:border-white/[0.07]">
                        <span className="text-[10px] text-slate-500 dark:text-slate-400">
                          Total across returned statuses
                        </span>
                        <strong className="text-sm text-slate-900 dark:text-white">
                          {number(statusTotal)}
                        </strong>
                      </div>
                    </div>
                  ) : (
                    <p className="py-6 text-xs text-slate-500 dark:text-slate-400">
                      No order status records available.
                    </p>
                  )}
                </Panel>

                <Panel
                  title="Customer activity"
                  subtitle="Active and inactive customer records"
                  icon="♙"
                >
                  <div className="rounded-2xl border border-teal-500/15 bg-gradient-to-br from-teal-50 via-white to-cyan-50/60 p-5 dark:from-teal-300/[0.08] dark:via-[#0e1827] dark:to-cyan-300/[0.025]">
                    <p className="text-[10px] font-semibold text-slate-500 dark:text-slate-400">
                      Active customers
                    </p>

                    <div className="mt-3 flex flex-wrap items-end justify-between gap-3">
                      <p className="text-4xl font-bold tracking-[-1.5px] text-slate-950 dark:text-white">
                        {data
                          ? number(data.customers.active_customers)
                          : "—"}
                      </p>

                      <span className="rounded-lg border border-teal-500/20 bg-white/80 px-2.5 py-1.5 text-[10px] font-bold text-teal-800 dark:bg-teal-300/[0.08] dark:text-teal-200">
                        {data && data.customers.total_customers
                          ? `${activePercent.toFixed(1)}% active`
                          : "—"}
                      </span>
                    </div>

                    <div className="mt-5 h-2 overflow-hidden rounded-full bg-slate-200 dark:bg-white/[0.08]">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-teal-500 to-cyan-400 transition-all duration-700"
                        style={{
                          width: `${activePercent}%`,
                        }}
                      />
                    </div>

                    <p className="mt-2.5 text-[9px] leading-4 text-slate-500 dark:text-slate-400">
                      Share of total customer records marked active.
                    </p>
                  </div>

                  <div className="mt-5 space-y-0">
                    {[
                      {
                        label: "Inactive customers",
                        value: data
                          ? number(data.customers.inactive_customers)
                          : "—",
                      },
                      {
                        label: "Total customer records",
                        value: data
                          ? number(data.customers.total_customers)
                          : "—",
                      },
                      {
                        label: "Ordering customers",
                        value: data
                          ? number(data.orders.ordering_customers)
                          : "—",
                      },
                    ].map((item) => (
                      <div
                        key={item.label}
                        className="flex items-center justify-between gap-3 border-b border-slate-100 py-3.5 last:border-0 dark:border-white/[0.06]"
                      >
                        <span className="text-xs text-slate-500 dark:text-slate-400">
                          {item.label}
                        </span>
                        <strong className="text-xs tabular-nums text-slate-900 dark:text-slate-100">
                          {item.value}
                        </strong>
                      </div>
                    ))}
                  </div>
                </Panel>
              </div>
            </div>

            {/* DETAILED TABLE */}
            <Panel
              title="Order status details"
              subtitle="Detailed breakdown returned by the analytics API"
              icon="▤"
            >
              <div className="overflow-x-auto">
                <table className="w-full min-w-[440px] text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-[9px] uppercase tracking-[1.4px] text-slate-500 dark:border-white/[0.09] dark:text-slate-400">
                      <th className="pb-4 pr-4 font-bold">
                        Order status
                      </th>
                      <th className="pb-4 pr-4 text-right font-bold">
                        Order count
                      </th>
                      <th className="pb-4 text-right font-bold">
                        Share of returned statuses
                      </th>
                    </tr>
                  </thead>

                  <tbody>
                    {statuses.map((item) => (
                      <tr
                        key={item.order_status}
                        className="border-b border-slate-100 transition-colors last:border-0 hover:bg-slate-50/80 dark:border-white/[0.05] dark:hover:bg-white/[0.025]"
                      >
                        <td className="py-4 pr-4">
                          <span className="flex items-center gap-2.5 font-semibold text-slate-800 dark:text-slate-200">
                            <span
                              className="h-2.5 w-2.5 rounded-[3px]"
                              style={{
                                backgroundColor:
                                  statusColors[item.order_status] ??
                                  "#64748b",
                              }}
                            />
                            {item.order_status}
                          </span>
                        </td>

                        <td className="py-4 pr-4 text-right tabular-nums text-slate-700 dark:text-slate-300">
                          {number(item.total)}
                        </td>

                        <td className="py-4 text-right tabular-nums text-slate-700 dark:text-slate-300">
                          {statusTotal
                            ? `${(
                                (item.total / statusTotal) *
                                100
                              ).toFixed(2)}%`
                            : "—"}
                        </td>
                      </tr>
                    ))}

                    {!statuses.length && (
                      <tr>
                        <td
                          colSpan={3}
                          className="py-8 text-center text-slate-500 dark:text-slate-400"
                        >
                          {loading
                            ? "Loading order statuses…"
                            : "No order status data available."}
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </Panel>

            {/* METRIC DEFINITION */}
            <div className="mt-6 rounded-2xl border border-amber-300/30 bg-amber-50/70 p-4 dark:border-amber-400/15 dark:bg-amber-300/[0.035] sm:p-5">
              <div className="flex items-start gap-3">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-amber-400/20 bg-amber-100 text-sm text-amber-800 dark:bg-amber-300/10 dark:text-amber-200">
                  ⓘ
                </span>

                <div className="text-xs leading-6 text-amber-950 dark:text-amber-100">
                  <strong className="text-xs">
                    Understand your metrics
                  </strong>
                  <p className="mt-1 text-[11px] leading-6 text-amber-900/80 dark:text-amber-100/70">
                    Revenue is the sum of recorded{" "}
                    <code className="rounded bg-amber-200/50 px-1.5 py-0.5 dark:bg-amber-300/10">
                      orders.final_amount
                    </code>{" "}
                    across all order statuses. It is not verified net
                    profit. Order-status totals may not sum to all orders
                    if the database contains statuses not returned by
                    the current breakdown.
                  </p>
                </div>
              </div>
            </div>

            {/* FOOTER */}
            <footer className="mt-8 flex flex-col justify-between gap-3 border-t border-slate-200/80 py-6 text-[10px] text-slate-500 dark:border-white/[0.07] dark:text-slate-500 sm:flex-row sm:items-center">
              <div>
                <p className="font-bold tracking-tight text-slate-700 dark:text-slate-300">
                  NovaCart <span className="text-teal-600 dark:text-teal-300">AI</span>
                </p>
                <p className="mt-1">
                  Business Intelligence Workspace
                </p>
              </div>

              <div className="sm:text-right">
                <p>
                  {data
                    ? `API snapshot: ${new Date(
                        data.generated_at
                      ).toLocaleString("en-IN")}`
                    : "Waiting for API data"}
                </p>
                <p className="mt-1 text-slate-400 dark:text-slate-600">
                  Data displayed from your connected analytics API
                </p>
              </div>
            </footer>
          </div>
        </div>
      </div>
    </main>
  );
}
 