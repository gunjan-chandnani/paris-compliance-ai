import { Link, useNavigate } from "react-router-dom";
import { useState } from "react";
import { useAuth, formatApiError } from "../lib/auth";
import { Compass, ArrowRight } from "lucide-react";
import GoogleButton from "../components/GoogleButton";

export default function Login() {
  const { login } = useAuth();
  const nav = useNavigate();
  const [email, setEmail] = useState("admin@fleetms.com");
  const [password, setPassword] = useState("Fleet@2026");
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setErr(""); setLoading(true);
    try {
      await login(email, password);
      nav("/dashboard");
    } catch (e) {
      setErr(formatApiError(e.response?.data?.detail) || e.message);
    } finally { setLoading(false); }
  };

  return (
    <div className="min-h-screen flex" style={{ background: "#060B19" }}>
      <div className="grain" />
      {/* left panel — image */}
      <div className="hidden lg:block relative flex-1 border-r border-white/10">
        <img
          src="https://images.pexels.com/photos/14020705/pexels-photo-14020705.jpeg"
          className="absolute inset-0 w-full h-full object-cover opacity-60"
          alt="port"
        />
        <div className="absolute inset-0" style={{ background: "linear-gradient(180deg, rgba(6,11,25,0.6) 0%, rgba(6,11,25,0.95) 100%)" }} />
        <div className="relative z-10 h-full flex flex-col justify-between p-12">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-sm flex items-center justify-center" style={{ background: "#D4AF37" }}>
              <Compass size={22} color="#060B19" strokeWidth={2.5} />
            </div>
            <div>
              <div className="font-display font-black text-2xl">PARIS</div>
              <div className="font-label">Compliance AI</div>
            </div>
          </div>
          <div>
            <div className="font-label mb-4">AI Maritime Compliance Assistant</div>
            <h1 className="font-display font-black text-5xl leading-tight mb-4">
              600+ ships.<br/>
              <span style={{ color: "#D4AF37" }}>Zero blind spots.</span>
            </h1>
            <p className="text-slate-300 max-w-md">
              Upload PSC & inspection reports. Get instant deficiency extraction,
              SOLAS/MARPOL-mapped corrective actions and detention-risk scoring —
              powered by Claude Sonnet 4.5.
            </p>
          </div>
          <div className="font-mono text-xs text-slate-500">FLEET MANAGEMENT LTD · IT DEV · MUMBAI</div>
        </div>
      </div>

      {/* right panel — form */}
      <div className="w-full lg:w-[460px] flex flex-col justify-center p-8 md:p-12 relative z-10">
        <div className="lg:hidden flex items-center gap-3 mb-10">
          <div className="w-10 h-10 rounded-sm flex items-center justify-center" style={{ background: "#D4AF37" }}>
            <Compass size={22} color="#060B19" strokeWidth={2.5} />
          </div>
          <div className="font-display font-black text-2xl">PARIS</div>
        </div>
        <div className="font-label mb-3">Bridge Access · Log In</div>
        <h2 className="font-display font-bold text-3xl mb-8">Enter the command deck.</h2>

        <form onSubmit={submit} className="space-y-4" data-testid="login-form">
          <div>
            <div className="font-label mb-2">Email</div>
            <input
              className="input" data-testid="login-email"
              value={email} onChange={(e) => setEmail(e.target.value)}
              placeholder="you@fleet.co" required
            />
          </div>
          <div>
            <div className="font-label mb-2">Password</div>
            <input
              type="password" className="input" data-testid="login-password"
              value={password} onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>
          {err && (
            <div className="chip chip-danger w-full" data-testid="login-error">{err}</div>
          )}
          <button
            disabled={loading} type="submit"
            className="btn-primary w-full flex items-center justify-center gap-2"
            data-testid="login-submit"
          >
            {loading ? "Authenticating…" : "Log in"} <ArrowRight size={16} />
          </button>
        </form>

        <div className="my-6 flex items-center gap-3">
          <div className="flex-1 h-px bg-white/10" />
          <div className="font-label">or</div>
          <div className="flex-1 h-px bg-white/10" />
        </div>
        <GoogleButton label="Continue with Google" testId="google-signin-btn"/>

        <div className="mt-6 text-sm text-slate-400">
          No account?{" "}
          <Link to="/register" className="text-[#D4AF37] hover:underline" data-testid="link-register">
            Request access
          </Link>
        </div>

        <div className="mt-10 pt-6 border-t border-white/10">
          <div className="font-label mb-2">Demo credentials</div>
          <div className="font-mono text-xs text-slate-300 space-y-1">
            <div>admin@fleetms.com · Fleet@2026</div>
            <div>captain@fleetms.com · Captain@2026</div>
          </div>
        </div>
      </div>
    </div>
  );
}
