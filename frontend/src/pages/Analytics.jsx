import { useEffect, useState } from "react";
import api from "../lib/api";
import Layout from "../components/Layout";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, LineChart, Line, PieChart, Pie, Cell, Legend } from "recharts";

const COLORS = ["#D4AF37", "#F5A623", "#FF3B30", "#32CD32", "#7DD3FC", "#C4B5FD", "#F472B6", "#94A3B8"];

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null;
  return (
    <div className="card p-3 font-mono text-xs">
      {label && <div className="text-slate-300 mb-1">{label}</div>}
      {payload.map((p, i) => (
        <div key={i} className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full" style={{ background: p.color || p.payload.fill }} />
          <span className="text-slate-400">{p.name}:</span>
          <span className="text-slate-50">{p.value}</span>
        </div>
      ))}
    </div>
  );
};

export default function Analytics() {
  const [stats, setStats] = useState(null);
  useEffect(() => { api.get("/analytics").then(({ data }) => setStats(data)); }, []);
  if (!stats) return <Layout><div className="p-10 text-slate-400">Loading…</div></Layout>;

  return (
    <Layout>
      <div className="p-6 md:p-10 max-w-[1600px]">
        <div className="mb-8">
          <div className="font-label mb-2">Fleet Analytics</div>
          <h1 className="font-display font-black text-3xl md:text-4xl">Compliance Intelligence</h1>
          <p className="text-slate-400 mt-2 text-sm">Aggregated view across the fleet.</p>
        </div>

        <div className="grid grid-cols-12 gap-6">
          <div className="col-span-12 lg:col-span-8 card p-5" data-testid="chart-categories">
            <div className="font-label mb-4">Deficiencies by Category</div>
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={stats.categories}>
                <CartesianGrid stroke="rgba(255,255,255,0.05)" strokeDasharray="0"/>
                <XAxis dataKey="name" tick={{ fill: "#94A3B8", fontSize: 11, fontFamily: "JetBrains Mono" }} interval={0} angle={-15} textAnchor="end" height={60}/>
                <YAxis tick={{ fill: "#94A3B8", fontSize: 11, fontFamily: "JetBrains Mono" }} />
                <Tooltip content={<CustomTooltip/>} cursor={{ fill: "rgba(212,175,55,0.05)" }} />
                <Bar dataKey="count" fill="#D4AF37" />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="col-span-12 lg:col-span-4 card p-5" data-testid="chart-severity">
            <div className="font-label mb-4">Severity Split</div>
            <ResponsiveContainer width="100%" height={280}>
              <PieChart>
                <Pie data={stats.severity} dataKey="count" nameKey="name" innerRadius={55} outerRadius={90} paddingAngle={4}>
                  {stats.severity.map((_, i) => <Cell key={i} fill={["#FF3B30", "#F5A623", "#32CD32"][i]} stroke="#060B19" strokeWidth={2}/>)}
                </Pie>
                <Legend formatter={(v) => <span style={{ color: "#94A3B8", fontFamily: "JetBrains Mono", fontSize: 11 }}>{v}</span>}/>
                <Tooltip content={<CustomTooltip/>} />
              </PieChart>
            </ResponsiveContainer>
          </div>

          <div className="col-span-12 lg:col-span-8 card p-5" data-testid="chart-risk-trend">
            <div className="font-label mb-4">Average Risk Score Trend</div>
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={stats.risk_trend}>
                <CartesianGrid stroke="rgba(255,255,255,0.05)"/>
                <XAxis dataKey="month" tick={{ fill: "#94A3B8", fontSize: 11, fontFamily: "JetBrains Mono" }}/>
                <YAxis tick={{ fill: "#94A3B8", fontSize: 11, fontFamily: "JetBrains Mono" }}/>
                <Tooltip content={<CustomTooltip/>}/>
                <Line type="monotone" dataKey="avg_risk" stroke="#F5A623" strokeWidth={2} dot={{ r: 4, fill: "#D4AF37" }} activeDot={{ r: 6 }}/>
              </LineChart>
            </ResponsiveContainer>
          </div>

          <div className="col-span-12 lg:col-span-4 card p-5" data-testid="top-ports">
            <div className="font-label mb-4">Top Inspection Ports</div>
            <div className="space-y-3">
              {stats.top_ports.length === 0 && <div className="text-slate-500 text-sm">No data yet.</div>}
              {stats.top_ports.map((p, i) => (
                <div key={p.port} className="flex items-center gap-3">
                  <div className="font-mono text-xs text-slate-500 w-6">{String(i+1).padStart(2,'0')}</div>
                  <div className="flex-1 min-w-0">
                    <div className="font-display text-sm truncate">{p.port}</div>
                    <div className="h-1 mt-1 bg-white/5 rounded-sm overflow-hidden">
                      <div className="h-full" style={{ width: `${Math.min(100, p.inspections*20)}%`, background: COLORS[i%COLORS.length] }} />
                    </div>
                  </div>
                  <div className="font-mono text-xs text-slate-400">{p.inspections}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </Layout>
  );
}
