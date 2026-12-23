import { ShieldCheck } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Button, Card } from "../components/ui";
import { errorMessage } from "../services/api";
import { useAuth } from "../services/auth";

const ROLE_HINTS = [
  { role: "admin", label: "Admin", username: "admin", desc: "Full access, user & RBAC management, delete docs, claim review" },
  { role: "developer", label: "Developer", username: "developer", desc: "Upload/seed docs, generate, validate, run evaluations, view traces" },
  { role: "end-user", label: "End User", username: "enduser", desc: "Browse docs, search, generate & view end-user release notes" },
] as const;

const RESERVED_SEEDED_USERNAMES = new Set<string>(ROLE_HINTS.map((r) => r.username));

export default function Login() {
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({ username: "", email: "", full_name: "", password: "" });

  function switchMode(next: "login" | "register") {
    setMode(next);
    if (next === "register" && RESERVED_SEEDED_USERNAMES.has(form.username.trim().toLowerCase())) {
      setForm({ ...form, username: "" });
    }
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      if (mode === "login") {
        const user = await login(form.username, form.password);
        toast.success(`Signed in as ${user.username} (${user.role})`);
      } else {
        const user = await register({
          username: form.username,
          email: form.email,
          full_name: form.full_name,
          password: form.password,
        });
        toast.success(`Account created as ${user.role}`);
      }
      navigate("/", { replace: true });
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-bg p-4">
      <div className="w-full max-w-4xl grid gap-4 md:grid-cols-2">
        <Card title="Trustworthy GenAI Platform">
          <div className="mb-4 flex items-center gap-2 text-primary">
            <ShieldCheck size={20} />
            <span className="text-sm font-semibold">Authentication &amp; Role-Based Access Control</span>
          </div>
          <div className="mb-4 flex gap-2">
            <Button size="sm" variant={mode === "login" ? "default" : "outline"} onClick={() => switchMode("login")}>Sign in</Button>
            <Button size="sm" variant={mode === "register" ? "default" : "outline"} onClick={() => switchMode("register")}>Create account</Button>
          </div>
          <form className="space-y-3" onSubmit={onSubmit}>
            <div>
              <label htmlFor="auth-username">{mode === "login" ? "Username or email" : "Unique username"}</label>
              <input
                id="auth-username"
                required
                placeholder={mode === "login" ? "admin, developer, or your username" : "e.g. chinna or pavan900"}
                value={form.username}
                onChange={(e) => setForm({ ...form, username: e.target.value })}
              />
              {mode === "register" && (
                <p className="mt-1 text-xs text-muted">
                  Pick your own unique username (multiple users can have the <code>end-user</code> role).
                </p>
              )}
            </div>
            {mode === "register" && (
              <>
                <div>
                  <label htmlFor="auth-email">Email</label>
                  <input id="auth-email" type="email" required placeholder="you@example.com" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
                </div>
                <div>
                  <label htmlFor="auth-name">Full name</label>
                  <input id="auth-name" placeholder="Your full name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
                </div>
                <div>
                  <label htmlFor="auth-role">Assigned role</label>
                  <input id="auth-role" value="end-user" disabled readOnly />
                </div>
              </>
            )}
            <div>
              <label htmlFor="auth-password">Password</label>
              <input id="auth-password" type="password" required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
            </div>
            <Button className="w-full" disabled={busy}>
              {busy ? "Please wait…" : mode === "login" ? "Sign in" : "Create end-user account"}
            </Button>
          </form>
          {mode === "register" && (
            <p className="mt-3 text-xs text-muted">
              Self-registration assigns the least-privileged <strong>end-user</strong> role. Administrators can upgrade roles in Users &amp; RBAC.
            </p>
          )}
        </Card>

        <Card title="Platform roles (multiple users per role)">
          <p className="mb-3 text-sm text-muted">
            Every account gets its own unique username and email. Multiple accounts can share any role below.
            Passwords come from environment variables (<code>DEMO_*_PASSWORD</code>):
          </p>
          <div className="space-y-2">
            {ROLE_HINTS.map((hint) => (
              <button
                key={hint.role}
                type="button"
                className="w-full rounded-md border border-line bg-bg p-3 text-left transition hover:border-primary"
                onClick={() => {
                  setMode("login");
                  setForm({ ...form, username: hint.username, password: "" });
                  document.getElementById("auth-password")?.focus();
                }}
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-sm">{hint.label}</span>
                  <span className="rounded bg-card px-2 py-0.5 text-xs font-mono text-primary">{hint.role}</span>
                </div>
                <p className="mt-1 text-xs text-muted">{hint.desc}</p>
                <p className="mt-1 text-xs font-mono text-muted">seeded sign-in username: {hint.username}</p>
              </button>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
