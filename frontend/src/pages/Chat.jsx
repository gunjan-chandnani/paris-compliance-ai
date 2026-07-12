import { useEffect, useRef, useState } from "react";
import api from "../lib/api";
import Layout from "../components/Layout";
import { Send, Loader2, Sparkles, MessageSquareText, Plus } from "lucide-react";

const SUGGESTIONS = [
  "What are the top 5 PSC deficiencies under Paris MoU in 2024?",
  "Draft a corrective action plan for expired EEBDs.",
  "Explain SOLAS Ch.II-2 Reg.10 in plain terms.",
  "How do I prepare for a USCG COC boarding?",
];

export default function Chat() {
  const [sessionId, setSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [sessions, setSessions] = useState([]);
  const scrollRef = useRef(null);

  const loadSessions = () => api.get("/chat/sessions").then(r => setSessions(r.data));

  useEffect(() => { loadSessions(); }, []);
  useEffect(() => { scrollRef.current?.scrollTo({ top: 9e9, behavior: "smooth" }); }, [messages, loading]);

  const openSession = async (sid) => {
    setSessionId(sid);
    const { data } = await api.get("/chat/history", { params: { session_id: sid } });
    setMessages(data);
  };

  const newChat = () => { setSessionId(null); setMessages([]); };

  const send = async (text) => {
    const q = (text ?? input).trim();
    if (!q) return;
    setInput("");
    setMessages((m) => [...m, { role: "user", content: q, created_at: new Date().toISOString() }]);
    setLoading(true);
    try {
      const { data } = await api.post("/chat", { message: q, session_id: sessionId });
      setSessionId(data.session_id);
      setMessages((m) => [...m, { role: "assistant", content: data.answer, created_at: new Date().toISOString() }]);
      loadSessions();
    } catch (e) {
      setMessages((m) => [...m, { role: "assistant", content: "⚠ " + (e.response?.data?.detail || e.message) }]);
    } finally { setLoading(false); }
  };

  return (
    <Layout>
      <div className="h-screen flex">
        {/* sessions panel */}
        <div className="hidden md:flex w-72 shrink-0 border-r border-white/10 flex-col" style={{ background: "#0A1120" }}>
          <div className="p-4 border-b border-white/10">
            <button onClick={newChat} className="btn-ghost w-full flex items-center justify-center gap-2" data-testid="new-chat-btn">
              <Plus size={14}/> New conversation
            </button>
          </div>
          <div className="flex-1 overflow-y-auto p-2 space-y-1" data-testid="chat-sessions">
            {sessions.length === 0 && <div className="text-xs text-slate-500 p-4">No prior sessions</div>}
            {sessions.map((s) => (
              <button
                key={s.session_id} onClick={() => openSession(s.session_id)}
                className={`w-full text-left p-3 border transition-colors ${sessionId===s.session_id ? "border-[#D4AF37] bg-[#141E33]" : "border-transparent hover:border-white/10 hover:bg-[#141E33]"}`}
              >
                <div className="text-xs text-slate-300 line-clamp-2">{s.last_msg}</div>
                <div className="font-mono text-[10px] text-slate-500 mt-1">{new Date(s.last_at).toLocaleString()}</div>
              </button>
            ))}
          </div>
        </div>

        {/* main chat */}
        <div className="flex-1 flex flex-col min-w-0">
          <div className="border-b border-white/10 px-6 py-4 flex items-center gap-3">
            <div className="w-8 h-8 rounded-sm flex items-center justify-center" style={{ background: "#D4AF37" }}>
              <Sparkles size={16} color="#060B19" />
            </div>
            <div>
              <div className="font-display font-bold">PARIS AI Assistant</div>
              <div className="font-label">Claude Sonnet 4.5 · SOLAS · MARPOL · ISM · ISPS</div>
            </div>
          </div>

          <div ref={scrollRef} className="flex-1 overflow-y-auto p-6 space-y-4" data-testid="chat-messages">
            {messages.length === 0 && (
              <div className="max-w-2xl mx-auto pt-10">
                <MessageSquareText className="mx-auto text-[#D4AF37] mb-4" size={28} />
                <div className="text-center mb-8">
                  <div className="font-display text-2xl font-bold mb-2">Ask PARIS AI anything.</div>
                  <div className="text-sm text-slate-400">Regulation lookups, corrective action plans, PSC guidance.</div>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {SUGGESTIONS.map((s) => (
                    <button key={s} onClick={() => send(s)} data-testid={`suggest-${s.slice(0,20)}`} className="card p-4 text-left text-sm text-slate-300 hover:border-[#D4AF37] transition-colors">
                      {s}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((m, i) => (
              <div key={i} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"} fade-up`}>
                <div className={`max-w-[75%] p-4 rounded-sm border ${
                  m.role === "user"
                    ? "bg-[#141E33] border-white/10"
                    : "bg-[#0D1526] border-[#D4AF37]/30"
                }`}>
                  <div className="font-label mb-2" style={{ color: m.role === "user" ? "#94A3B8" : "#D4AF37" }}>
                    {m.role === "user" ? "You" : "PARIS AI"}
                  </div>
                  <div className="text-sm text-slate-100 whitespace-pre-wrap leading-relaxed">{m.content}</div>
                </div>
              </div>
            ))}
            {loading && (
              <div className="flex justify-start">
                <div className="bg-[#0D1526] border border-[#D4AF37]/30 p-4 rounded-sm flex items-center gap-2 text-slate-300 text-sm">
                  <Loader2 className="animate-spin" size={14} /> PARIS is thinking…
                </div>
              </div>
            )}
          </div>

          <div className="border-t border-white/10 p-4">
            <form onSubmit={(e)=>{e.preventDefault(); send();}} className="flex gap-3 max-w-4xl mx-auto">
              <input
                className="input flex-1" data-testid="chat-input" value={input}
                onChange={(e)=>setInput(e.target.value)}
                placeholder="Ask about SOLAS, MARPOL, PSC deficiencies…"
              />
              <button type="submit" disabled={loading || !input.trim()} className="btn-primary flex items-center gap-2" data-testid="chat-send">
                <Send size={14}/> Send
              </button>
            </form>
          </div>
        </div>
      </div>
    </Layout>
  );
}
