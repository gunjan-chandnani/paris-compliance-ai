import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import api from "../lib/api";
import Layout from "../components/Layout";
import { AlertTriangle, ShieldCheck, FileWarning, Ship as ShipIcon, ChevronRight, MapPin } from "lucide-react";
import { ComposableMap, Geographies, Geography, Marker } from "react-simple-maps";

const GEO_URL = "https://cdn.jsdelivr.net/npm/world-atlas@2/countries-110m.json";

function riskColor(score) {
  if (score >= 70) return "#FF3B30";
  if (score >= 40) return "#F5A623";
  if (score > 0) return "#D4AF37";
  return "#32CD32";
}
function riskLabel(score) {
  if (score >= 70) return "CRITICAL";
  if (score >= 40) return "HIGH";
  if (score > 0) return "MEDIUM";
  return "LOW";
}

export default function Dashboard() {
  const nav = useNavigate();
  const [ships, setShips] = useState([]);
  const [stats, setStats] = useState(null);

  useEffect(() => {
    (async () => {
      const [s, a] = await Promise.all([api.get("/ships"), api.get("/analytics")]);
      setShips(s.data); setStats(a.data);
    })();
  }, []);

  const kpi = [
    { label: "Ships Under Watch", value: stats?.total_ships ?? "—", icon: ShipIcon, tone: "#D4AF37" },
    { label: "Open Deficiencies", value: stats?.total_deficiencies ?? "—", icon: FileWarning, tone: "#F5A623" },
    { label: "Detention Risks", value: stats?.detention_risk_count ?? "—", icon: AlertTriangle, tone: "#FF3B30" },
    { label: "Critical Reports", value: stats?.critical_reports ?? "—", icon: ShieldCheck, tone: "#32CD32" },
  ];

  return (
    <Layout>
      <div className="p-6 md:p-10 max-w-[1600px]">
        <div className="mb-8 fade-up">
          <div className="font-label mb-2">Fleet Command · Live</div>
          <h1 className="font-display font-black text-3xl md:text-4xl">Global Fleet Overview</h1>
          <p className="text-slate-400 mt-2 max-w-2xl text-sm">
            Real-time compliance posture across the fleet. Colour-coded markers reflect AI-computed risk scores from the latest inspection reports.
          </p>
        </div>

        {/* KPIs */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6" data-testid="kpi-grid">
          {kpi.map((k) => (
            <div key={k.label} className="card p-5 fade-up" data-testid={`kpi-${k.label.toLowerCase().replace(/ /g,'-')}`}>
              <div className="flex items-center justify-between mb-3">
                <div className="font-label">{k.label}</div>
                <k.icon size={16} style={{ color: k.tone }} />
              </div>
              <div className="font-mono text-3xl font-bold" style={{ color: k.tone }}>{k.value}</div>
            </div>
          ))}
        </div>

        {/* Map + Ship List */}
        <div className="grid grid-cols-12 gap-6">
          <div className="col-span-12 lg:col-span-8 card p-4 fade-up" data-testid="ship-map">
            <div className="flex items-center justify-between px-2 pb-3">
              <div className="font-label">Live Ship Positions</div>
              <div className="flex items-center gap-4 text-[10px] font-mono">
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full" style={{background:"#32CD32"}} />OK</span>
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full" style={{background:"#D4AF37"}} />MED</span>
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full" style={{background:"#F5A623"}} />HIGH</span>
                <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full" style={{background:"#FF3B30"}} />CRIT</span>
              </div>
            </div>
            <div style={{ background: "#060B19" }} className="rounded-sm">
              <ComposableMap projectionConfig={{ scale: 145 }} style={{ width: "100%", height: 420 }}>
                <Geographies geography={GEO_URL}>
                  {({ geographies }) =>
                    geographies.map((geo) => (
                      <Geography
                        key={geo.rsmKey} geography={geo}
                        style={{
                          default: { fill: "#141E33", stroke: "rgba(255,255,255,0.08)", strokeWidth: 0.5, outline: "none" },
                          hover: { fill: "#1B2947", outline: "none" },
                          pressed: { fill: "#1B2947", outline: "none" },
                        }}
                      />
                    ))
                  }
                </Geographies>
                {ships.map((s) => {
                  const c = riskColor(s.risk_score || 0);
                  return (
                    <Marker key={s.id} coordinates={[s.lng, s.lat]} data-testid={`marker-${s.imo}`}>
                      <circle r={12} fill={c} opacity={0.2} className="ship-pulse" />
                      <circle
                        r={4.5} fill={c} stroke="#060B19" strokeWidth={1.5}
                        style={{ cursor: "pointer" }}
                        onClick={() => nav(`/ships/${s.id}`)}
                      />
                    </Marker>
                  );
                })}
              </ComposableMap>
            </div>
          </div>

          <div className="col-span-12 lg:col-span-4 card p-4 fade-up" data-testid="ship-list">
            <div className="font-label px-2 pb-3">Fleet Roster</div>
            <div className="space-y-1 max-h-[420px] overflow-y-auto pr-1">
              {ships.map((s) => (
                <button
                  key={s.id} onClick={() => nav(`/ships/${s.id}`)}
                  data-testid={`ship-card-${s.imo}`}
                  className="w-full text-left p-3 border border-transparent hover:border-white/10 hover:bg-[#141E33] transition-colors flex items-start gap-3 group"
                >
                  <div className="w-1 self-stretch rounded-sm" style={{ background: riskColor(s.risk_score || 0) }} />
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between">
                      <div className="font-display font-semibold text-sm truncate">{s.name}</div>
                      <ChevronRight size={14} className="text-slate-500 group-hover:text-slate-200 shrink-0" />
                    </div>
                    <div className="flex items-center gap-2 mt-1 text-[10px] font-mono text-slate-400 uppercase tracking-wider">
                      <MapPin size={10} /> IMO {s.imo} · {s.flag} · {s.type}
                    </div>
                    <div className="flex items-center gap-2 mt-2">
                      <span className="chip" style={{ borderColor: riskColor(s.risk_score||0)+"66", color: riskColor(s.risk_score||0) }}>
                        Risk {s.risk_score || 0} · {riskLabel(s.risk_score || 0)}
                      </span>
                      <span className="font-mono text-[10px] text-slate-500">{s.open_deficiencies || 0} defs</span>
                    </div>
                  </div>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </Layout>
  );
}
