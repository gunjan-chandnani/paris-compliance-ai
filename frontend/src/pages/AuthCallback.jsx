import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import api from "../lib/api";
import { useAuth } from "../lib/auth";
import { Compass, Loader2 } from "lucide-react";

// REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
export default function AuthCallback() {
  const nav = useNavigate();
  const { refresh } = useAuth();
  const [err, setErr] = useState("");
  const done = useRef(false);

  useEffect(() => {
    if (done.current) return;
    done.current = true;

    const hash = window.location.hash || "";
    const m = hash.match(/session_id=([^&]+)/);
    if (!m) { nav("/login", { replace: true }); return; }
    const sessionId = decodeURIComponent(m[1]);

    (async () => {
      try {
        const { data } = await api.post("/auth/google/session", { session_id: sessionId });
        if (data.token) localStorage.setItem("paris_token", data.token);
        // strip fragment from URL
        window.history.replaceState({}, "", window.location.pathname);
        await refresh();
        nav("/dashboard", { replace: true });
      } catch (e) {
        setErr(e.response?.data?.detail || e.message || "Google sign-in failed");
      }
    })();
  }, [nav, refresh]);

  return (
    <div className="min-h-screen flex items-center justify-center" style={{ background: "#060B19" }}>
      <div className="grain" />
      <div className="text-center relative z-10">
        <div className="w-14 h-14 mx-auto mb-4 rounded-sm flex items-center justify-center" style={{ background: "#D4AF37" }}>
          <Compass size={28} color="#060B19" strokeWidth={2.5} />
        </div>
        {err ? (
          <>
            <div className="chip chip-danger inline-flex mb-3" data-testid="callback-error">{err}</div>
            <div>
              <button className="btn-ghost" onClick={() => nav("/login")}>Back to login</button>
            </div>
          </>
        ) : (
          <>
            <div className="flex items-center justify-center gap-2 text-slate-300 font-mono text-sm mb-2">
              <Loader2 className="animate-spin" size={16} /> Completing sign-in…
            </div>
            <div className="font-label">Establishing bridge access</div>
          </>
        )}
      </div>
    </div>
  );
}
