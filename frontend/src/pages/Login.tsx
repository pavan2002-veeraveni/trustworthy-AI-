import { useQuery } from "@tanstack/react-query";
import { ShieldCheck } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Button, Card } from "../components/ui";
import { errorMessage, get } from "../services/api";
import { useAuth } from "../services/auth";

interface RoleAccount {
  role: string;
  label: string;
  username: string;
  desc: string;
  password?: string;
}

const DEFAULT_ROLE_HINTS: readonly RoleAccount[] = [
  { role: "admin", label: "Admin", username: "admin", desc: "Full access, user & RBAC management, delete docs, claim review" },
  { role: "developer", label: "Developer", username: "developer", desc: "Upload/seed docs, generate, validate, run evaluations, view traces" },
  { role: "end-user", label: "End User", username: "enduser", desc: "Browse docs, search, generate & view end-user release notes" },
];

const RESERVED_SEEDED_USERNAMES = new Set<string>(DEFAULT_ROLE_HINTS.map((r) => r.username));

export default function Login() {
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({ username: "", email: "", full_name: "", password: "" });

  const demoQuery = useQuery({
    queryKey: ["demo-accounts"],
    retry: false,
    staleTime: 60_000,
    queryFn: () => get<RoleAccount[]>("/auth/demo-accounts"),
  });
  const roleCards = demoQuery.data && demoQuery.data.length > 0 ? demoQuery.data : DEFAULT_ROLE_HINTS;
  const hasDemoPasswords = Boolean(demoQuery.data?.some((a) => a.password));

  function switchMode(next: "login" | "register") {
    setMode(next);
    if (next === "register" && RESERVED_SEEDED_USERNAMES.has(form.username.trim().toLowerCase())) {
      setForm({ ...form, username: "", password: "" });
    }
  }

  async function signInWith(username: string, password: string) {
    setBusy(true);
    try {
      const user = await login(username, password);
      toast.success(`Signed in as ${user.username} (${user.role})`);
      navigate("/", { replace: true });
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (mode === "login") {
      await signInWith(form.username, form.password);
      return;
    }
    setBusy(true);
    try {
      const user = await register({
        username: form.username,
        email: form.email,
        full_name: form.full_name,
        password: form.password,
      });
      toast.success(`Account created as ${user.role}`);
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

        <Card title="Demo accounts (multiple users per role)">
          <p className="mb-3 text-sm text-muted">
            {hasDemoPasswords
              ? "Click a demo account below to fill credentials, or use Quick sign in:"
              : "Every account gets its own unique username and email. Multiple accounts can share any role below:"}
          </p>
          <div className="space-y-2">
            {roleCards.map((account) => (
              <div
                key={account.role}
                className="rounded-md border border-line bg-bg p-3 transition hover:border-primary"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-sm">{account.label}</span>
                  <span className="rounded bg-card px-2 py-0.5 text-xs font-mono text-primary">{account.role}</span>
                </div>
                <p className="mt-1 text-xs text-muted">{account.desc}</p>
                <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-mono text-muted">
                    {account.password ? `${account.username} / ${account.password}` : `username: ${account.username}`}
                  </span>
                  <div className="flex gap-1.5">
                    <Button
                      size="sm"
                      variant="outline"
                      type="button"
                      disabled={busy}
                      onClick={() => {
                        setMode("login");
                        setForm({ ...form, username: account.username, password: account.password ?? "" });
                        if (!account.password) document.getElementById("auth-password")?.focus();
                      }}
                    >
                      Fill
                    </Button>
                    {account.password && (
                      <Button
                        size="sm"
                        type="button"
                        disabled={busy}
                        onClick={() => signInWith(account.username, account.password!)}
                      >
                        Sign in
                      </Button>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
