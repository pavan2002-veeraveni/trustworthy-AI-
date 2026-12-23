import type { ReactNode } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { Card } from "../components/ui";
import AppLayout from "../layouts/AppLayout";
import Dashboard from "../pages/Dashboard";
import Evaluation from "../pages/Evaluation";
import Generate from "../pages/Generate";
import Knowledge from "../pages/Knowledge";
import Login from "../pages/Login";
import Repairs from "../pages/Repairs";
import Reports from "../pages/Reports";
import Retrieval from "../pages/Retrieval";
import Streaming from "../pages/Streaming";
import Traces from "../pages/Traces";
import Users from "../pages/Users";
import Validation from "../pages/Validation";
import { useAuth } from "../services/auth";
import type { Role } from "../types";

function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) return <p className="p-6 text-sm text-muted">Checking session…</p>;
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

function RequireRole({ roles, children }: { roles: Role[]; children: ReactNode }) {
  const { user } = useAuth();
  if (!user || !roles.includes(user.role)) {
    return (
      <Card title="403 — Access denied">
        <p className="text-sm text-muted">
          Your role (<strong>{user?.role ?? "guest"}</strong>) does not have permission to access this page.
          Required role: <strong>{roles.join(" or ")}</strong>.
        </p>
      </Card>
    );
  }
  return <>{children}</>;
}

export default function AppRoutes() {
  const { user } = useAuth();
  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/" replace /> : <Login />} />
      <Route element={<RequireAuth><AppLayout /></RequireAuth>}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/generate" element={<Generate />} />
        <Route path="/validation" element={<RequireRole roles={["admin", "developer"]}><Validation /></RequireRole>} />
        <Route path="/repairs" element={<RequireRole roles={["admin", "developer"]}><Repairs /></RequireRole>} />
        <Route path="/knowledge" element={<Knowledge />} />
        <Route path="/retrieval" element={<Retrieval />} />
        <Route path="/evaluation" element={<RequireRole roles={["admin", "developer"]}><Evaluation /></RequireRole>} />
        <Route path="/streaming" element={<Streaming />} />
        <Route path="/traces" element={<RequireRole roles={["admin", "developer"]}><Traces /></RequireRole>} />
        <Route path="/reports" element={<Reports />} />
        <Route path="/users" element={<RequireRole roles={["admin"]}><Users /></RequireRole>} />
        <Route path="*" element={<p>Page not found.</p>} />
      </Route>
    </Routes>
  );
}
