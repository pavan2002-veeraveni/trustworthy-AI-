import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";
import { Badge, Button, Card, Pager, Status, Table } from "../components/ui";
import { errorMessage, get, getPage, http, post } from "../services/api";
import { useAuth } from "../services/auth";
import type { AuthUser, Role } from "../types";

const ROLES: Role[] = ["admin", "developer", "end-user"];

export default function Users() {
  const client = useQueryClient();
  const { user: currentUser } = useAuth();
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [roleFilter, setRoleFilter] = useState("");
  const [form, setForm] = useState({ username: "", email: "", full_name: "", password: "", role: "developer" as Role });

  const users = useQuery({
    queryKey: ["users", page, q, roleFilter],
    queryFn: () => getPage<AuthUser[]>("/users", { page, page_size: 10, q, role: roleFilter }),
  });
  const rbac = useQuery({
    queryKey: ["rbac-matrix"],
    queryFn: () => get<Record<Role, string[]>>("/users/rbac"),
  });

  const done = (msg: string) => ({
    onSuccess: () => { toast.success(msg); client.invalidateQueries({ queryKey: ["users"] }); },
    onError: (err: unknown) => toast.error(errorMessage(err)),
  });

  const create = useMutation({
    mutationFn: () => post<AuthUser>("/users", form),
    onSuccess: () => {
      toast.success("User created");
      setForm({ username: "", email: "", full_name: "", password: "", role: "developer" });
      client.invalidateQueries({ queryKey: ["users"] });
    },
    onError: (err: unknown) => toast.error(errorMessage(err)),
  });
  const changeRole = useMutation({
    mutationFn: (v: { id: string; role: Role }) => post<AuthUser>(`/users/${v.id}/role`, { role: v.role }),
    ...done("Role updated"),
  });
  const changeStatus = useMutation({
    mutationFn: (v: { id: string; is_active: boolean }) => post<AuthUser>(`/users/${v.id}/status`, { is_active: v.is_active }),
    ...done("Account status updated"),
  });
  const remove = useMutation({
    mutationFn: (id: string) => http.delete(`/users/${id}`),
    ...done("User deleted"),
  });

  function onCreate(e: FormEvent) {
    e.preventDefault();
    create.mutate();
  }

  return (
    <div className="space-y-4">
      <Card title="Create user">
        <form className="grid gap-3 md:grid-cols-6" onSubmit={onCreate}>
          <input placeholder="Username" required value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} />
          <input placeholder="Email" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          <input placeholder="Full name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
          <input placeholder="Password (6+ chars)" type="password" minLength={6} required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
          <select aria-label="New user role" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as Role })}>
            {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
          </select>
          <Button disabled={create.isPending}>Add user</Button>
        </form>
      </Card>

      <Card title="Users & roles">
        <div className="mb-2 flex flex-wrap gap-2">
          <input aria-label="Search users" className="min-w-48 flex-1" placeholder="Search username, email, or name" value={q}
            onChange={(e) => { setQ(e.target.value); setPage(1); }} />
          <select aria-label="Filter role" className="w-40" value={roleFilter} onChange={(e) => { setRoleFilter(e.target.value); setPage(1); }}>
            <option value="">All roles</option>
            {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
          </select>
        </div>
        <Status query={users} empty={users.data?.data.length === 0} />
        <Table head={["User", "Email", "Role", "Status", "Actions"]}>
          {users.data?.data.map((u) => {
            const isSelf = u.id === currentUser?.id;
            return (
              <tr key={u.id}>
                <td><span className="font-medium">{u.username}</span>{u.full_name && <><br /><span className="text-xs text-muted">{u.full_name}</span></>}</td>
                <td>{u.email ?? "—"}</td>
                <td>
                  <select aria-label={`Role for ${u.username}`} className="w-36" disabled={isSelf || changeRole.isPending}
                    value={u.role} onChange={(e) => changeRole.mutate({ id: u.id, role: e.target.value as Role })}>
                    {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
                  </select>
                </td>
                <td><Badge value={u.is_active ? "active" : "inactive"} /></td>
                <td className="whitespace-nowrap space-x-1">
                  <Button size="sm" variant="outline" disabled={isSelf || changeStatus.isPending}
                    onClick={() => changeStatus.mutate({ id: u.id, is_active: !u.is_active })}>
                    {u.is_active ? "Deactivate" : "Activate"}
                  </Button>
                  <Button size="sm" variant="danger" disabled={isSelf || remove.isPending}
                    onClick={() => window.confirm(`Delete user ${u.username}?`) && remove.mutate(u.id)}>
                    Delete
                  </Button>
                </td>
              </tr>
            );
          })}
        </Table>
        {users.data && <Pager page={page} size={10} total={users.data.meta.total} onPage={setPage} />}
      </Card>

      {rbac.data && (
        <Card title="RBAC permission matrix">
          <Table head={["Role", "Granted permissions"]}>
            {ROLES.map((role) => (
              <tr key={role}>
                <td className="font-mono font-semibold">{role}</td>
                <td className="flex flex-wrap gap-1">
                  {(rbac.data[role] ?? []).map((p) => (
                    <span key={p} className="rounded border border-line bg-bg px-2 py-0.5 text-xs font-mono">{p}</span>
                  ))}
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
    </div>
  );
}
