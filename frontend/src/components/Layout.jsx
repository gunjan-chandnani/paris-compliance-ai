import Sidebar from "./Sidebar";

export default function Layout({ children }) {
  return (
    <div className="min-h-screen flex" style={{ background: "#060B19" }}>
      <div className="grain" />
      <Sidebar />
      <main className="flex-1 relative z-10 overflow-x-hidden">{children}</main>
    </div>
  );
}
