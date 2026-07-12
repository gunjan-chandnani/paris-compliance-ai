import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import api from "../lib/api";
import Layout from "../components/Layout";
import { Upload, Loader2, FileText, AlertTriangle, FileUp, X } from "lucide-react";
import { toast } from "sonner";

const SAMPLE = `PORT STATE CONTROL INSPECTION - PARIS MOU
Vessel: MV Andaman Pride | Port: Rotterdam | Inspector: J. van Dijk
Findings:
1. Fire main line - two hydrant valves seized, cannot be operated.
2. Immersion suits - 4 units past service date by 3 months.
3. Garbage record book - not maintained since last month.
4. ECDIS - lack of familiarisation record for 2nd officer.
5. Emergency generator - failed to start on load test, black smoke observed.
Detention considered pending rectification of items 1 and 5.`;

export default function UploadReport() {
  const nav = useNavigate();
  const [ships, setShips] = useState([]);
  const [shipId, setShipId] = useState("");
  const [insp, setInsp] = useState("PSC");
  const [port, setPort] = useState("");
  const [inspector, setInspector] = useState("");
  const [text, setText] = useState("");
  const [file, setFile] = useState(null);
  const [mode, setMode] = useState("text"); // text | pdf
  const [drag, setDrag] = useState(false);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const fileRef = useRef(null);

  useEffect(() => {
    api.get("/ships").then(({ data }) => {
      setShips(data);
      if (data.length) setShipId(data[0].id);
    });
  }, []);

  const pickFile = (f) => {
    if (!f) return;
    const ok = ["application/pdf", "text/plain"].includes(f.type);
    if (!ok) return toast.error("Only PDF or .txt supported");
    if (f.size > 15 * 1024 * 1024) return toast.error("Max size 15 MB");
    setFile(f);
  };

  const onDrop = (e) => {
    e.preventDefault(); setDrag(false);
    if (e.dataTransfer.files?.[0]) pickFile(e.dataTransfer.files[0]);
  };

  const submit = async (e) => {
    e.preventDefault();
    if (!shipId) return;
    setLoading(true); setResult(null);
    try {
      let data;
      if (mode === "pdf") {
        if (!file) { toast.error("Attach a PDF or .txt first"); setLoading(false); return; }
        const fd = new FormData();
        fd.append("file", file);
        fd.append("ship_id", shipId);
        fd.append("inspection_type", insp);
        fd.append("port", port);
        fd.append("inspector", inspector);
        ({ data } = await api.post("/reports/analyze-pdf", fd, {
          headers: { "Content-Type": "multipart/form-data" },
        }));
      } else {
        if (!text.trim()) { toast.error("Paste report text first"); setLoading(false); return; }
        ({ data } = await api.post("/reports/analyze", {
          ship_id: shipId, inspection_type: insp, port, inspector, report_text: text,
        }));
      }
      setResult(data);
      toast.success("AI analysis complete", {
        description: `${data.deficiencies?.length || 0} deficiencies · risk ${data.risk_score}`,
      });
    } catch (e) {
      toast.error("Analysis failed", { description: e.response?.data?.detail || e.message });
    } finally { setLoading(false); }
  };

  return (
    <Layout>
      <div className="p-6 md:p-10 max-w-6xl">
        <div className="mb-8">
          <div className="font-label mb-2">Report Analysis · AI Extraction</div>
          <h1 className="font-display font-black text-3xl md:text-4xl">Upload Inspection Report</h1>
          <p className="text-slate-400 mt-2 text-sm max-w-2xl">
            Drop a PDF or paste raw PSC / Flag / Class / Internal inspection text.
            Claude Sonnet 4.6 extracts structured deficiencies, maps them to SOLAS/MARPOL regulations,
            suggests corrective actions and computes a detention-risk score.
          </p>
        </div>

        {/* Mode toggle */}
        <div className="inline-flex border border-white/10 rounded-sm mb-6" data-testid="mode-toggle">
          {[
            { k: "text", label: "Paste text", icon: FileText },
            { k: "pdf", label: "Upload PDF", icon: FileUp },
          ].map((m) => (
            <button
              key={m.k} type="button" onClick={() => setMode(m.k)}
              data-testid={`mode-${m.k}`}
              className={`flex items-center gap-2 px-5 py-2.5 font-mono text-xs uppercase tracking-wider transition-colors ${
                mode === m.k ? "bg-[#D4AF37] text-[#060B19]" : "text-slate-300 hover:bg-[#141E33]"
              }`}
            >
              <m.icon size={13}/> {m.label}
            </button>
          ))}
        </div>

        <form onSubmit={submit} className="grid grid-cols-12 gap-6" data-testid="upload-form">
          <div className="col-span-12 lg:col-span-8 card p-5 space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div>
                <div className="font-label mb-2">Vessel</div>
                <select className="input" data-testid="upload-ship" value={shipId} onChange={(e)=>setShipId(e.target.value)}>
                  {ships.map((s) => <option key={s.id} value={s.id}>{s.name} (IMO {s.imo})</option>)}
                </select>
              </div>
              <div>
                <div className="font-label mb-2">Inspection type</div>
                <select className="input" data-testid="upload-type" value={insp} onChange={(e)=>setInsp(e.target.value)}>
                  <option>PSC</option><option>Flag</option><option>Class</option><option>Internal</option>
                </select>
              </div>
              <div>
                <div className="font-label mb-2">Port</div>
                <input className="input" data-testid="upload-port" value={port} onChange={(e)=>setPort(e.target.value)} placeholder="Rotterdam" />
              </div>
              <div>
                <div className="font-label mb-2">Inspector</div>
                <input className="input" data-testid="upload-inspector" value={inspector} onChange={(e)=>setInspector(e.target.value)} placeholder="Name (Authority)" />
              </div>
            </div>

            {mode === "text" ? (
              <div>
                <div className="flex items-center justify-between mb-2">
                  <div className="font-label">Raw report text</div>
                  <button type="button" onClick={()=>setText(SAMPLE)} className="font-label hover:text-[#D4AF37] transition-colors" data-testid="load-sample">
                    Load sample →
                  </button>
                </div>
                <textarea
                  className="input font-mono text-xs" style={{ minHeight: 260 }} data-testid="upload-text"
                  value={text} onChange={(e)=>setText(e.target.value)}
                  placeholder="Paste PSC/Flag/Class/Internal inspection report text here…"
                />
                <div className="font-mono text-xs text-slate-500 flex items-center gap-2 mt-2">
                  <FileText size={12} /> {text.length} chars
                </div>
              </div>
            ) : (
              <div>
                <div className="font-label mb-2">PDF or text file</div>
                <div
                  onDragOver={(e)=>{e.preventDefault(); setDrag(true);}}
                  onDragLeave={()=>setDrag(false)}
                  onDrop={onDrop}
                  onClick={()=>fileRef.current?.click()}
                  data-testid="dropzone"
                  className={`cursor-pointer border-2 border-dashed p-10 text-center transition-colors ${
                    drag ? "border-[#D4AF37] bg-[#141E33]" : "border-white/20 hover:border-white/40"
                  }`}
                  style={{ minHeight: 240 }}
                >
                  <input
                    ref={fileRef} type="file" hidden accept="application/pdf,text/plain"
                    onChange={(e)=>pickFile(e.target.files?.[0])}
                    data-testid="file-input"
                  />
                  {!file ? (
                    <>
                      <FileUp size={38} className="mx-auto mb-3 text-[#D4AF37]" />
                      <div className="font-display text-lg mb-1">Drop PDF here or click to browse</div>
                      <div className="font-mono text-xs text-slate-500">PDF · TXT · max 15 MB</div>
                    </>
                  ) : (
                    <div className="flex items-center justify-center gap-4">
                      <FileText size={30} className="text-[#D4AF37]"/>
                      <div className="text-left">
                        <div className="font-display text-sm truncate max-w-xs" data-testid="file-name">{file.name}</div>
                        <div className="font-mono text-[10px] text-slate-500">{(file.size/1024).toFixed(1)} KB · {file.type || "unknown"}</div>
                      </div>
                      <button type="button" onClick={(e)=>{e.stopPropagation(); setFile(null);}} className="text-slate-400 hover:text-[#FF3B30] transition-colors" data-testid="clear-file">
                        <X size={16}/>
                      </button>
                    </div>
                  )}
                </div>
              </div>
            )}

            <div className="flex items-center justify-end">
              <button disabled={loading} className="btn-primary flex items-center gap-2" data-testid="upload-submit">
                {loading ? <><Loader2 size={16} className="animate-spin" /> Analyzing…</> : <><Upload size={16} /> Analyze with AI</>}
              </button>
            </div>
          </div>

          <div className="col-span-12 lg:col-span-4 card p-5" data-testid="analysis-result">
            <div className="font-label mb-3">AI Output</div>
            {!result && !loading && (
              <div className="text-slate-500 text-sm py-16 text-center">
                <AlertTriangle size={22} className="mx-auto mb-3 text-slate-600" />
                Awaiting report…
              </div>
            )}
            {loading && (
              <div className="text-slate-400 text-sm py-16 text-center">
                <Loader2 size={22} className="mx-auto mb-3 animate-spin text-[#D4AF37]" />
                Claude Sonnet 4.6 scanning report…
              </div>
            )}
            {result && (
              <div className="space-y-4">
                <div className="text-center py-3 border border-white/10 rounded-sm">
                  <div className="font-label mb-1">Risk Score</div>
                  <div className="font-mono text-4xl font-bold" style={{ color: result.risk_score >= 70 ? "#FF3B30" : result.risk_score >= 40 ? "#F5A623" : "#32CD32" }}>
                    {result.risk_score}
                  </div>
                  <div className="mt-1 font-mono text-xs text-slate-400">{result.risk_level}</div>
                </div>
                {result.detention_risk && (
                  <div className="chip chip-danger w-full justify-center py-2">⚠ Detention risk flagged</div>
                )}
                <div>
                  <div className="font-label mb-2">Summary</div>
                  <p className="text-sm text-slate-300 leading-relaxed">{result.summary}</p>
                </div>
                {result.source_file_url && (
                  <a
                    href={`${process.env.REACT_APP_BACKEND_URL}${result.source_file_url}`}
                    target="_blank" rel="noreferrer"
                    className="btn-ghost w-full flex items-center justify-center gap-2" data-testid="view-source-btn"
                  >
                    <FileText size={14}/> View source file
                  </a>
                )}
                <button
                  onClick={() => nav(`/ships/${result.ship_id}`)}
                  className="btn-ghost w-full" data-testid="view-ship-btn"
                >
                  View full ship profile →
                </button>
              </div>
            )}
          </div>
        </form>
      </div>
    </Layout>
  );
}
