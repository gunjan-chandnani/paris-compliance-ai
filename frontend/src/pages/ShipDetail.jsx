import { useEffect, useRef, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import api, { API_BASE } from "../lib/api";
import Layout from "../components/Layout";
import { ArrowLeft, Anchor, MapPin, Flag, FileDown, MessageSquareText, ShieldAlert, Camera, Paperclip, Trash2, ImagePlus, FileText, ExternalLink } from "lucide-react";
import { toast } from "sonner";

const BACKEND = process.env.REACT_APP_BACKEND_URL;

function riskColor(score) {
  if (score >= 70) return "#FF3B30";
  if (score >= 40) return "#F5A623";
  if (score > 0) return "#D4AF37";
  return "#32CD32";
}
const sevClass = (s) => s === "HIGH" ? "chip-danger" : s === "MEDIUM" ? "chip-warn" : "chip-ok";
const abs = (u) => (u?.startsWith("http") ? u : `${BACKEND}${u}`);

export default function ShipDetail() {
  const { id } = useParams();
  const nav = useNavigate();
  const [ship, setShip] = useState(null);
  const photoRef = useRef(null);
  const certRef = useRef(null);
  const [certName, setCertName] = useState("");

  const load = () => api.get(`/ships/${id}`).then(({data}) => setShip(data));
  useEffect(() => { load(); }, [id]);
  if (!ship) return <Layout><div className="p-10 text-slate-400">Loading…</div></Layout>;

  const rc = riskColor(ship.risk_score || 0);
  const reports = ship.reports || [];
  const certs = ship.certificates || [];

  const uploadShipPhoto = async (f) => {
    if (!f) return;
    const fd = new FormData(); fd.append("file", f);
    try {
      await api.post(`/ships/${id}/photo`, fd, { headers: { "Content-Type": "multipart/form-data" } });
      toast.success("Ship photo updated");
      load();
    } catch (e) { toast.error("Upload failed", { description: e.response?.data?.detail || e.message }); }
  };

  const uploadCert = async (f) => {
    if (!f) return;
    if (!certName.trim()) { toast.error("Enter certificate name first"); return; }
    const fd = new FormData(); fd.append("file", f); fd.append("name", certName);
    try {
      await api.post(`/ships/${id}/certificates`, fd, { headers: { "Content-Type": "multipart/form-data" } });
      toast.success(`${certName} attached`);
      setCertName("");
      load();
    } catch (e) { toast.error("Upload failed", { description: e.response?.data?.detail || e.message }); }
  };

  const deleteCert = async (cid) => {
    if (!window.confirm("Remove this certificate?")) return;
    await api.delete(`/ships/${id}/certificates/${cid}`);
    toast.success("Certificate removed");
    load();
  };

  const attachEvidence = async (reportId, defIndex, f) => {
    if (!f) return;
    const fd = new FormData(); fd.append("file", f);
    try {
      await api.post(`/reports/${reportId}/deficiencies/${defIndex}/evidence`, fd,
        { headers: { "Content-Type": "multipart/form-data" } });
      toast.success("Evidence attached");
      load();
    } catch (e) { toast.error("Upload failed", { description: e.response?.data?.detail || e.message }); }
  };

  const exportPdf = () => window.print();

  return (
    <Layout>
      <div className="p-6 md:p-10 max-w-6xl">
        <button onClick={() => nav(-1)} className="text-slate-400 hover:text-[#D4AF37] flex items-center gap-1 text-xs font-mono uppercase tracking-wider mb-6" data-testid="back-btn">
          <ArrowLeft size={14}/> Back
        </button>

        <div className="grid grid-cols-12 gap-6 mb-6">
          {/* Ship photo panel */}
          <div className="col-span-12 lg:col-span-4 card overflow-hidden relative group">
            <input ref={photoRef} type="file" accept="image/*" hidden data-testid="ship-photo-input"
                   onChange={(e)=>uploadShipPhoto(e.target.files?.[0])}/>
            {ship.photo_url ? (
              <img src={abs(ship.photo_url)} alt={ship.name} className="w-full h-56 object-cover" data-testid="ship-photo"/>
            ) : (
              <div className="w-full h-56 flex flex-col items-center justify-center text-slate-500 bg-[#0A1120]" style={{
                backgroundImage: "url(https://images.pexels.com/photos/35982637/pexels-photo-35982637.jpeg)",
                backgroundSize: "cover", backgroundPosition: "center",
              }}>
                <div className="absolute inset-0 bg-[#060B19]/70"/>
                <Camera size={26} className="mb-2 text-slate-400 relative z-10"/>
                <div className="font-label relative z-10">No vessel photo</div>
              </div>
            )}
            <button
              onClick={()=>photoRef.current?.click()}
              className="absolute top-3 right-3 btn-ghost text-[10px] flex items-center gap-1.5 bg-[#060B19]/80 backdrop-blur"
              data-testid="upload-ship-photo-btn"
            >
              <ImagePlus size={12}/> {ship.photo_url ? "Change" : "Add photo"}
            </button>
          </div>

          <div className="col-span-12 lg:col-span-5 card p-6">
            <div className="font-label mb-2">Vessel Profile</div>
            <h1 className="font-display font-black text-2xl md:text-3xl mb-4">{ship.name}</h1>
            <div className="grid grid-cols-2 gap-4 text-sm">
              <div>
                <div className="font-label mb-1">IMO</div>
                <div className="font-mono text-slate-100">{ship.imo}</div>
              </div>
              <div>
                <div className="font-label mb-1">Type</div>
                <div className="font-mono text-slate-100 flex items-center gap-1.5"><Anchor size={12}/> {ship.type}</div>
              </div>
              <div>
                <div className="font-label mb-1">Flag</div>
                <div className="font-mono text-slate-100 flex items-center gap-1.5"><Flag size={12}/> {ship.flag}</div>
              </div>
              <div>
                <div className="font-label mb-1">Position</div>
                <div className="font-mono text-slate-100 flex items-center gap-1.5"><MapPin size={12}/> {ship.lat.toFixed(2)}, {ship.lng.toFixed(2)}</div>
              </div>
            </div>
            <div className="mt-6 flex gap-3 flex-wrap">
              <button onClick={() => nav(`/upload`)} className="btn-primary" data-testid="add-report-btn">+ New inspection</button>
              <button onClick={() => nav(`/chat`)} className="btn-ghost flex items-center gap-2" data-testid="ask-ai-btn"><MessageSquareText size={14}/> Ask PARIS AI</button>
              <button onClick={exportPdf} className="btn-ghost flex items-center gap-2" data-testid="export-pdf-btn"><FileDown size={14}/> Export PDF</button>
            </div>
          </div>

          <div className="col-span-12 lg:col-span-3 card p-6 flex flex-col items-center justify-center">
            <div className="font-label mb-3">Risk Score</div>
            <div className="relative w-32 h-32">
              <svg viewBox="0 0 100 100" className="w-full h-full -rotate-90">
                <circle cx="50" cy="50" r="42" fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="8"/>
                <circle cx="50" cy="50" r="42" fill="none" stroke={rc} strokeWidth="8"
                  strokeDasharray={`${(ship.risk_score/100)*264} 264`} strokeLinecap="round"/>
              </svg>
              <div className="absolute inset-0 flex flex-col items-center justify-center">
                <div className="font-mono text-3xl font-bold" style={{ color: rc }}>{ship.risk_score}</div>
                <div className="font-label mt-1">/ 100</div>
              </div>
            </div>
            {reports[0]?.detention_risk && (
              <div className="chip chip-danger mt-3"><ShieldAlert size={12}/> Detention</div>
            )}
          </div>
        </div>

        {/* Certificates */}
        <div className="card p-6 mb-6" data-testid="certificates-panel">
          <div className="flex items-start justify-between mb-4 flex-wrap gap-3">
            <div>
              <div className="font-label mb-1">Statutory & Class Certificates</div>
              <div className="text-xs text-slate-500">Attach IOPP, ISM DOC, SMC, Class certs, etc.</div>
            </div>
            <div className="flex gap-2 items-center">
              <input
                className="input" style={{ minWidth: 200 }} placeholder="Certificate name" data-testid="cert-name"
                value={certName} onChange={(e)=>setCertName(e.target.value)}
              />
              <input ref={certRef} type="file" hidden accept="application/pdf,image/*" data-testid="cert-file-input"
                     onChange={(e)=>uploadCert(e.target.files?.[0])}/>
              <button onClick={()=>certRef.current?.click()} className="btn-ghost flex items-center gap-2 text-xs" data-testid="add-cert-btn">
                <Paperclip size={12}/> Attach
              </button>
            </div>
          </div>
          {certs.length === 0 ? (
            <div className="text-slate-500 text-sm py-4">No certificates uploaded.</div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {certs.map((c) => (
                <div key={c.id} className="border border-white/10 p-3 flex items-center gap-3" data-testid={`cert-${c.id}`}>
                  <div className="w-9 h-9 flex items-center justify-center border border-white/10">
                    <FileText size={16} className="text-[#D4AF37]"/>
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="font-display text-sm truncate">{c.name}</div>
                    <div className="font-mono text-[10px] text-slate-500 truncate">{c.filename}</div>
                  </div>
                  <a href={abs(c.url)} target="_blank" rel="noreferrer" className="text-slate-400 hover:text-[#D4AF37] transition-colors" data-testid={`cert-open-${c.id}`}>
                    <ExternalLink size={14}/>
                  </a>
                  <button onClick={()=>deleteCert(c.id)} className="text-slate-500 hover:text-[#FF3B30] transition-colors" data-testid={`cert-delete-${c.id}`}>
                    <Trash2 size={14}/>
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card p-6" data-testid="reports-panel">
          <div className="font-label mb-4">Inspection History · {reports.length} reports</div>
          {reports.length === 0 && (
            <div className="text-slate-500 text-sm py-8 text-center">
              No inspection reports yet. Upload one to see AI-extracted deficiencies.
            </div>
          )}
          <div className="space-y-6">
            {reports.map((r) => (
              <div key={r.id} className="border border-white/10 p-5" data-testid={`report-${r.id}`}>
                <div className="flex items-start justify-between mb-3 flex-wrap gap-3">
                  <div>
                    <div className="flex items-center gap-2 mb-1 flex-wrap">
                      <span className="chip chip-brass">{r.inspection_type}</span>
                      {r.port && <span className="font-mono text-xs text-slate-400">· {r.port}</span>}
                      {r.inspector && <span className="font-mono text-xs text-slate-500">· {r.inspector}</span>}
                      {r.source_file_url && (
                        <a href={abs(r.source_file_url)} target="_blank" rel="noreferrer" className="chip chip-brass hover:underline flex items-center gap-1" data-testid={`source-${r.id}`}>
                          <FileText size={10}/> source PDF
                        </a>
                      )}
                    </div>
                    <div className="font-mono text-[10px] text-slate-500 uppercase tracking-wider">
                      {new Date(r.created_at).toLocaleString()}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="chip" style={{ borderColor: riskColor(r.risk_score||0)+"66", color: riskColor(r.risk_score||0) }}>
                      Risk {r.risk_score} · {r.risk_level}
                    </span>
                    {r.detention_risk && <span className="chip chip-danger">DETENTION RISK</span>}
                  </div>
                </div>
                <p className="text-sm text-slate-300 mb-4 leading-relaxed">{r.summary}</p>

                {r.deficiencies?.length > 0 && (
                  <div>
                    <div className="font-label mb-2">Deficiencies ({r.deficiencies.length})</div>
                    <div className="space-y-2">
                      {r.deficiencies.map((d, i) => (
                        <div key={i} className="grid grid-cols-12 gap-3 p-3 bg-[#0A1120] border border-white/5">
                          <div className="col-span-12 md:col-span-3">
                            <div className="flex items-center gap-2 flex-wrap">
                              <span className={`chip ${sevClass(d.severity)}`}>{d.severity}</span>
                              <span className="font-mono text-[10px] text-slate-400">{d.code || "N/A"}</span>
                            </div>
                            <div className="font-label mt-2">{d.category}</div>
                          </div>
                          <div className="col-span-12 md:col-span-6">
                            <div className="text-sm text-slate-100 mb-1">{d.description}</div>
                            <div className="font-mono text-[10px] text-slate-500">{d.regulation}</div>
                            {d.evidence?.length > 0 && (
                              <div className="flex gap-2 mt-2 flex-wrap">
                                {d.evidence.map((ev) => (
                                  ev.mime?.startsWith("image/") ? (
                                    <a key={ev.id} href={abs(ev.url)} target="_blank" rel="noreferrer" className="block" data-testid={`evidence-${ev.id}`}>
                                      <img src={abs(ev.url)} alt="evidence" className="w-14 h-14 object-cover border border-white/10 hover:border-[#D4AF37] transition-colors"/>
                                    </a>
                                  ) : (
                                    <a key={ev.id} href={abs(ev.url)} target="_blank" rel="noreferrer" className="chip chip-brass flex items-center gap-1">
                                      <FileText size={10}/> {ev.filename}
                                    </a>
                                  )
                                ))}
                              </div>
                            )}
                          </div>
                          <div className="col-span-12 md:col-span-3">
                            <div className="font-label mb-1">Corrective action</div>
                            <div className="text-xs text-slate-300">{d.corrective_action}</div>
                            {d.deadline_days && <div className="font-mono text-[10px] text-[#D4AF37] mt-1">⏱ {d.deadline_days}d</div>}
                            <label className="mt-2 inline-flex items-center gap-1 text-[10px] font-mono uppercase tracking-wider text-slate-400 hover:text-[#D4AF37] cursor-pointer transition-colors" data-testid={`evidence-btn-${r.id}-${i}`}>
                              <input type="file" hidden accept="image/*,application/pdf" onChange={(e)=>attachEvidence(r.id, i, e.target.files?.[0])}/>
                              <Paperclip size={11}/> Attach evidence
                            </label>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {r.recommendations?.length > 0 && (
                  <div className="mt-4">
                    <div className="font-label mb-2">Recommendations</div>
                    <ul className="text-sm text-slate-300 space-y-1 list-disc list-inside">
                      {r.recommendations.map((rec, i) => <li key={i}>{rec}</li>)}
                    </ul>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
    </Layout>
  );
}
