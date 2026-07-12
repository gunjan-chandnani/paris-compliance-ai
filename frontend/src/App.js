import { BrowserRouter, Routes, Route, Navigate, useLocation } from "react-router-dom";
import { Toaster } from "sonner";
import { AuthProvider, useAuth } from "./lib/auth";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Dashboard from "./pages/Dashboard";
import UploadReport from "./pages/UploadReport";
import Chat from "./pages/Chat";
import Analytics from "./pages/Analytics";
import ShipDetail from "./pages/ShipDetail";
import AuthCallback from "./pages/AuthCallback";
import "./index.css";

function Protected({ children }) {
  const { user, loading } = useAuth();
  if (loading || user === null) {
    return (
      <div className="min-h-screen flex items-center justify-center" style={{ background: "#060B19" }}>
        <div className="font-label text-slate-400">Initialising bridge…</div>
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return children;
}

function GuestOnly({ children }) {
  const { user, loading } = useAuth();
  if (loading || user === null) return null;
  if (user) return <Navigate to="/dashboard" replace />;
  return children;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Toaster theme="dark" position="top-right" toastOptions={{
          style: { background: "#0D1526", border: "1px solid rgba(255,255,255,0.1)", color: "#F8FAFC", fontFamily: "JetBrains Mono, monospace", fontSize: "0.8rem" }
        }}/>
        <AppRouter />
      </BrowserRouter>
    </AuthProvider>
  );
}

function AppRouter() {
  const location = useLocation();
  // Synchronously detect Google OAuth callback (session_id in URL fragment)
  // before ProtectedRoute or /me check runs.
  if (location.hash?.includes("session_id=")) {
    return <AuthCallback />;
  }
  return (
    <Routes>
      <Route path="/login" element={<GuestOnly><Login/></GuestOnly>}/>
      <Route path="/register" element={<GuestOnly><Register/></GuestOnly>}/>
      <Route path="/dashboard" element={<Protected><Dashboard/></Protected>}/>
      <Route path="/ships/:id" element={<Protected><ShipDetail/></Protected>}/>
      <Route path="/upload" element={<Protected><UploadReport/></Protected>}/>
      <Route path="/chat" element={<Protected><Chat/></Protected>}/>
      <Route path="/analytics" element={<Protected><Analytics/></Protected>}/>
      <Route path="*" element={<Navigate to="/dashboard" replace/>}/>
    </Routes>
  );
}
