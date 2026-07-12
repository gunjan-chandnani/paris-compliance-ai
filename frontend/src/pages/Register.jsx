import { Link, useNavigate } from "react-router-dom";
import { useState } from "react";
import { useAuth, formatApiError } from "../lib/auth";
import { ArrowRight, Compass } from "lucide-react";
import GoogleButton from "../components/GoogleButton";

export default function Register() {
  const { register } = useAuth();
  const nav = useNavigate();
  const [form, setForm] = useState({ name: "", email: "", password: "", role: "captain" });
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setErr(""); setLoading(true);
    try {
      await register(form);
      nav("/dashboard");
    } catch (e) {
      setErr(formatApiError(e.response?.data?.detail) || e.message);
    } finally { setLoading(false); }
  };

  const upd = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  return (
    <div className="min-h-screen flex items-center justify-start p-8 md:p-16" style={{ background: "#060B19" }}>
      <div className="grain" />
      <div className="w-full max-w-md relative z-10">
        <div className="flex items-center gap-3 mb-8">
          <div className="w-10 h-10 rounded-sm flex items-center justify-center" style={{ background: "#D4AF37" }}>
            <Compass size={22} color="#060B19" strokeWidth={2.5} />
          </div>
          <div>
            <div className="font-display font-black text-xl">PARIS</div>
            <div className="font-label">Compliance AI</div>
          </div>
        </div>
        <div className="font-label mb-3">Request Access</div>
        <h1 className="font-display font-bold text-3xl mb-8">Join the fleet.</h1>

        <form onSubmit={submit} className="space-y-4" data-testid="register-form">
          <div>
            <div className="font-label mb-2">Full name</div>
            <input className="input" data-testid="reg-name" value={form.name} onChange={upd("name")} required />
          </div>
          <div>
            <div className="font-label mb-2">Email</div>
            <input className="input" data-testid="reg-email" type="email" value={form.email} onChange={upd("email")} required />
          </div>
          <div>
            <div className="font-label mb-2">Password</div>
            <input className="input" data-testid="reg-password" type="password" value={form.password} onChange={upd("password")} required minLength={6} />
          </div>
          <div>
            <div className="font-label mb-2">Role</div>
            <select className="input" data-testid="reg-role" value={form.role} onChange={upd("role")}>
              <option value="captain">Captain</option>
              <option value="fleet_manager">Fleet Manager</option>
              <option value="compliance_officer">Compliance Officer</option>
            </select>
          </div>
          {err && <div className="chip chip-danger w-full" data-testid="register-error">{err}</div>}
          <button disabled={loading} className="btn-primary w-full flex items-center justify-center gap-2" data-testid="register-submit">
            {loading ? "Creating…" : "Create account"} <ArrowRight size={16} />
          </button>
        </form>

        <div className="my-6 flex items-center gap-3">
          <div className="flex-1 h-px bg-white/10" />
          <div className="font-label">or</div>
          <div className="flex-1 h-px bg-white/10" />
        </div>
        <GoogleButton label="Sign up with Google" testId="google-signup-btn"/>

        <div className="mt-6 text-sm text-slate-400">
          Already have an account?{" "}
          <Link to="/login" className="text-[#D4AF37] hover:underline" data-testid="link-login">Log in</Link>
        </div>
      </div>
    </div>
  );
}
