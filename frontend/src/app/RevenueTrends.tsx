
"use client";

import { useEffect, useState } from "react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from "recharts";

type Trend = {
  month: string;
  total_orders: number;
  revenue: number;
};

const API_URL =
  "http://127.0.0.1:8000/api/analytics/revenue-trends";

const money = (value: number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(value);

const shortMoney = (value: number) => {
  if (value >= 1_00_00_000) {
    return `₹${(value / 1_00_00_000).toFixed(2)}Cr`;
  }
  if (value >= 1_00_000) {
    return `₹${(value / 1_00_000).toFixed(2)}L`;
  }
  return money(value);
};

const formatMonth = (month: string) => {
  const [year, monthNumber] = month.split("-").map(Number);
  return new Date(year, monthNumber - 1, 1).toLocaleDateString(
    "en-IN",
    { month: "short", year: "2-digit" }
  );
};

export default function RevenueTrends() {
  const [trends, setTrends] = useState<Trend[]>([]);
  const [metric, setMetric] = useState<"revenue" | "orders">("revenue");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function fetchTrends() {
      try {
        const response = await fetch(API_URL, { cache: "no-store" });

        if (!response.ok) {
          throw new Error("Could not fetch monthly analytics.");
        }

        const result = await response.json();

        if (result.status !== "success" || !Array.isArray(result.data)) {
          throw new Error("Unexpected API response.");
        }

        if (!cancelled) {
          setTrends(result.data);
        }
      } catch {
        if (!cancelled) {
          setError(
            "Monthly trends could not load. Check the backend API."
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void fetchTrends();

    return () => {
      cancelled = true;
    };
  }, []);

  const chartData = trends.map((item) => ({
    ...item,
    monthLabel: formatMonth(item.month),
  }));

  console.log("NovaCart chart debug:", {
  loading,
  error,
  trendsCount: trends.length,
  firstRecord: trends[0],
});

  const isRevenue = metric === "revenue";

  return (
    <section className="mb-6 rounded-xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="text-sm font-bold text-slate-900">
            Sales performance
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Monthly trends · Live data from novacart_db
          </p>
        </div>

        <div className="flex rounded-lg bg-slate-100 p-1">
          <button
            onClick={() => setMetric("revenue")}
            className={`rounded-md px-3 py-2 text-xs font-semibold ${
              isRevenue
                ? "bg-white text-teal-700 shadow-sm"
                : "text-slate-500 hover:text-slate-800"
            }`}
          >
            Revenue
          </button>
          <button
            onClick={() => setMetric("orders")}
            className={`rounded-md px-3 py-2 text-xs font-semibold ${
              !isRevenue
                ? "bg-white text-indigo-700 shadow-sm"
                : "text-slate-500 hover:text-slate-800"
            }`}
          >
            Orders
          </button>
        </div>
      </div>

      {loading ? (
        <p className="py-16 text-center text-sm text-slate-500">
          Loading monthly trends…
        </p>
      ) : error ? (
        <p role="alert" className="py-12 text-center text-sm text-rose-600">
          {error}
        </p>
      ) : chartData.length === 0 ? (
        <p className="py-12 text-center text-sm text-slate-500">
          No monthly records available.
        </p>
      ) : (
        <>
          <div className="mb-4 flex items-center gap-2">
            <span
              className={`h-2.5 w-2.5 rounded-full ${
                isRevenue ? "bg-teal-500" : "bg-indigo-500"
              }`}
            />
            <span className="text-xs font-medium text-slate-600">
              {isRevenue ? "Recorded monthly revenue" : "Monthly order count"}
            </span>
          </div>

          <div className="h-[300px] w-full sm:h-[360px]">
            <ResponsiveContainer width="100%" height="100%">
              {isRevenue ? (
                <LineChart
                  data={chartData}
                  margin={{ top: 10, right: 12, left: 8, bottom: 8 }}
                >
                  <CartesianGrid
                    stroke="#e2e8f0"
                    strokeDasharray="3 3"
                    vertical={false}
                  />
                  <XAxis
                    dataKey="monthLabel"
                    tick={{ fontSize: 10, fill: "#64748b" }}
                    tickLine={false}
                    axisLine={false}
                    minTickGap={20}
                  />
                  <YAxis
                    tickFormatter={shortMoney}
                    tick={{ fontSize: 10, fill: "#64748b" }}
                    tickLine={false}
                    axisLine={false}
                    width={75}
                  />
                  <Tooltip
                    labelFormatter={(_, payload) =>
                      payload?.[0]?.payload?.month ?? ""
                    }
                    formatter={(value) => [
                      money(Number(value)),
                      "Revenue",
                    ]}
                    contentStyle={{
                      borderRadius: 10,
                      border: "1px solid #e2e8f0",
                      fontSize: 12,
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="revenue"
                    name="Revenue"
                    stroke="#0d9488"
                    strokeWidth={3}
                    dot={false}
                    activeDot={{ r: 6, strokeWidth: 0 }}
                  />
                </LineChart>
              ) : (
                <BarChart
                  data={chartData}
                  margin={{ top: 10, right: 12, left: 0, bottom: 8 }}
                >
                  <CartesianGrid
                    stroke="#e2e8f0"
                    strokeDasharray="3 3"
                    vertical={false}
                  />
                  <XAxis
                    dataKey="monthLabel"
                    tick={{ fontSize: 10, fill: "#64748b" }}
                    tickLine={false}
                    axisLine={false}
                    minTickGap={20}
                  />
                  <YAxis
                    tickFormatter={(value) =>
                      new Intl.NumberFormat("en-IN", {
                        notation: "compact",
                        maximumFractionDigits: 1,
                      }).format(Number(value))
                    }
                    tick={{ fontSize: 10, fill: "#64748b" }}
                    tickLine={false}
                    axisLine={false}
                    width={45}
                  />
                  <Tooltip
                    labelFormatter={(_, payload) =>
                      payload?.[0]?.payload?.month ?? ""
                    }
                    formatter={(value) => [
                      new Intl.NumberFormat("en-IN").format(Number(value)),
                      "Orders",
                    ]}
                    contentStyle={{
                      borderRadius: 10,
                      border: "1px solid #e2e8f0",
                      fontSize: 12,
                    }}
                  />
                  <Bar
                    dataKey="total_orders"
                    name="Orders"
                    fill="#6366f1"
                    radius={[4, 4, 0, 0]}
                    maxBarSize={32}
                  />
                </BarChart>
              )}
            </ResponsiveContainer>
          </div>

          <p className="mt-3 text-[10px] leading-5 text-slate-500">
            {isRevenue
              ? "Revenue represents recorded final order amounts across all statuses, not net profit."
              : "Counts include recorded orders with a non-null order date."}
            {" "}Hover over the chart to inspect monthly values.
          </p>
        </>
      )}
    </section>
  );
}
