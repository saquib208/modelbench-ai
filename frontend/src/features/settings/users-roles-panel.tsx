"use client";

import { useMemo, useState, type FormEvent } from "react";

import {
  Badge,
  Button,
  EmptyState,
  FormField,
  Input,
  Select,
} from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useApi } from "@/lib/use-api";

const ROLE_OPTIONS = [
  { value: "admin", label: "Admin" },
  { value: "qa_engineer", label: "QA Engineer" },
  { value: "security_reviewer", label: "Security Reviewer" },
  { value: "viewer", label: "Viewer" },
] as const;

const ROLE_LABELS: Record<string, string> = {
  admin: "Admin",
  qa_engineer: "QA Engineer",
  security_reviewer: "Security Reviewer",
  viewer: "Viewer",
};

const EMPTY_NEW_USER = {
  name: "",
  email: "",
  role: "viewer",
  password: "",
};

export interface UsersRolesPanelProps {
  roles: Record<string, any>[];
}

export function UsersRolesPanel({ roles }: UsersRolesPanelProps) {
  const usersApi = useApi(() => api.users.list(), []);
  const [newUser, setNewUser] = useState({ ...EMPTY_NEW_USER });
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [resetTarget, setResetTarget] = useState<string | null>(null);
  const [resetPassword, setResetPassword] = useState("");

  const users = useMemo(
    () => (Array.isArray(usersApi.data) ? (usersApi.data as Record<string, any>[]) : []),
    [usersApi.data],
  );

  const memberCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const user of users) {
      const role = String(user.role ?? "");
      counts[role] = (counts[role] ?? 0) + 1;
    }
    return counts;
  }, [users]);

  function fail(err: unknown, fallback: string) {
    setError(err instanceof Error ? err.message : fallback);
  }

  async function runAction(
    actionKey: string,
    action: () => Promise<void>,
    successMessage: string,
  ) {
    setBusy(actionKey);
    setMessage(null);
    setError(null);
    try {
      await action();
      if (successMessage) setMessage(successMessage);
      await usersApi.reload();
    } catch (err) {
      fail(err, "Action failed");
    } finally {
      setBusy(null);
    }
  }

  async function addUser(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy("create");
    setMessage(null);
    setError(null);
    try {
      await api.users.create({
        name: newUser.name.trim(),
        email: newUser.email.trim(),
        role: newUser.role,
        password: newUser.password,
      });
      setNewUser({ ...EMPTY_NEW_USER });
      setMessage("User created.");
      await usersApi.reload();
    } catch (err) {
      fail(err, "Could not create user");
    } finally {
      setBusy(null);
    }
  }

  async function updateRole(user: Record<string, any>, role: string) {
    await runAction(
      `role-${user.id}`,
      async () => {
        await api.users.update(String(user.id), { role });
      },
      `${user.name}'s role updated to ${ROLE_LABELS[role] ?? role}.`,
    );
  }

  async function toggleActive(user: Record<string, any>) {
    const nextActive = !user.is_active;
    await runAction(
      `active-${user.id}`,
      async () => {
        await api.users.update(String(user.id), { is_active: nextActive });
      },
      `${user.name} ${nextActive ? "activated" : "deactivated"}.`,
    );
  }

  async function submitReset(event: FormEvent<HTMLFormElement>, user: Record<string, any>) {
    event.preventDefault();
    setBusy(`reset-${user.id}`);
    setMessage(null);
    setError(null);
    try {
      await api.users.resetPassword(String(user.id), { new_password: resetPassword });
      setResetPassword("");
      setResetTarget(null);
      setMessage(`Password reset for ${user.name}.`);
      await usersApi.reload();
    } catch (err) {
      fail(err, "Could not reset password");
    } finally {
      setBusy(null);
    }
  }

  async function revokeSessions(user: Record<string, any>) {
    await runAction(
      `revoke-${user.id}`,
      async () => {
        const result = await api.users.revokeSessions(String(user.id));
        setMessage(
          `Revoked ${Number(result.revoked_sessions ?? 0)} session(s) for ${user.name}.`,
        );
      },
      "",
    );
  }

  return (
    <div className="flex flex-col gap-gutter-lg">
      {message ? (
        <p
          role="status"
          className="rounded border border-outline-variant bg-surface-container-lowest px-gutter-md py-gutter-sm font-body text-body-sm text-on-surface"
        >
          {message}
        </p>
      ) : null}
      {error ? (
        <p
          role="alert"
          className="rounded border border-error/30 bg-error-container px-gutter-md py-gutter-sm font-body text-body-sm text-on-error-container"
        >
          {error}
        </p>
      ) : null}

      <section aria-label="Role catalog" className="grid gap-gutter-md md:grid-cols-2">
        {roles.map((role) => {
          const key = String(role.key ?? "");
          const permissions = Array.isArray(role.permissions)
            ? (role.permissions as string[])
            : [];
          return (
            <div
              key={key}
              className="flex flex-col gap-gutter-sm rounded border border-outline-variant p-gutter-md"
            >
              <div className="flex items-start justify-between gap-gutter-sm">
                <div>
                  <p className="font-headline text-headline-sm">{role.name}</p>
                  <p className="font-mono text-mono-sm text-on-surface-variant">{key}</p>
                </div>
                <Badge variant="outline">{memberCounts[key] ?? 0} member(s)</Badge>
              </div>
              <p className="font-body text-body-sm text-on-surface-variant">
                {role.description}
              </p>
              <div>
                <p className="font-label text-label-sm uppercase text-on-surface-variant">
                  Permissions
                </p>
                <div className="mt-1 flex flex-wrap gap-gutter-xs">
                  {permissions.length === 0 ? (
                    <span className="font-body text-body-sm text-on-surface-variant">
                      No permissions
                    </span>
                  ) : (
                    permissions.map((permission) => (
                      <Badge key={permission} variant="neutral">
                        {permission === "*" ? "Full access" : permission}
                      </Badge>
                    ))
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </section>

      <section aria-label="Add user" className="rounded border border-outline-variant p-gutter-md">
        <h3 className="font-headline text-headline-sm">Add user</h3>
        <form onSubmit={addUser} className="mt-gutter-md grid gap-gutter-md md:grid-cols-2">
          <FormField id="user-new-name" label="Name" required>
            <Input
              id="user-new-name"
              value={newUser.name}
              onChange={(event) => setNewUser({ ...newUser, name: event.target.value })}
              autoComplete="off"
              required
              disabled={busy !== null}
            />
          </FormField>
          <FormField id="user-new-email" label="Email" required>
            <Input
              id="user-new-email"
              type="email"
              value={newUser.email}
              onChange={(event) => setNewUser({ ...newUser, email: event.target.value })}
              autoComplete="off"
              required
              disabled={busy !== null}
            />
          </FormField>
          <FormField id="user-new-role" label="Role" required>
            <Select
              id="user-new-role"
              value={newUser.role}
              onChange={(event) => setNewUser({ ...newUser, role: event.target.value })}
              disabled={busy !== null}
            >
              {ROLE_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField
            id="user-new-password"
            label="Initial password"
            required
            hint="At least 12 characters."
          >
            <Input
              id="user-new-password"
              type="password"
              autoComplete="new-password"
              minLength={12}
              value={newUser.password}
              onChange={(event) => setNewUser({ ...newUser, password: event.target.value })}
              required
              disabled={busy !== null}
            />
          </FormField>
          <div className="md:col-span-2">
            <Button type="submit" disabled={busy !== null}>
              {busy === "create" ? "Adding…" : "Add user"}
            </Button>
          </div>
        </form>
      </section>

      <section aria-label="Workspace users">
        <h3 className="font-headline text-headline-sm">Users</h3>
        {usersApi.loading && !usersApi.data ? (
          <p className="mt-gutter-sm font-body text-body-sm text-on-surface-variant">
            Loading users…
          </p>
        ) : usersApi.error && !usersApi.data ? (
          <p role="alert" className="mt-gutter-sm font-body text-body-sm text-error">
            {usersApi.error}
          </p>
        ) : users.length === 0 ? (
          <div className="mt-gutter-sm">
            <EmptyState
              compact
              title="No local users"
              description="Create a local user to grant scoped workspace access."
            />
          </div>
        ) : (
          <div className="scrollbar-subtle mt-gutter-sm overflow-x-auto">
            <table className="w-full min-w-[820px] text-left">
              <caption className="sr-only">Local workspace users</caption>
              <thead>
                <tr className="border-b border-outline-variant font-label text-label-sm uppercase text-on-surface-variant">
                  <th scope="col" className="px-gutter-sm py-gutter-sm">Name</th>
                  <th scope="col" className="px-gutter-sm py-gutter-sm">Email</th>
                  <th scope="col" className="px-gutter-sm py-gutter-sm">Role</th>
                  <th scope="col" className="px-gutter-sm py-gutter-sm">Status</th>
                  <th scope="col" className="px-gutter-sm py-gutter-sm">Last login</th>
                  <th scope="col" className="px-gutter-sm py-gutter-sm">Actions</th>
                </tr>
              </thead>
              <tbody>
                {users.map((user) => {
                  const userId = String(user.id);
                  const rowBusy = busy !== null && busy.endsWith(userId);
                  return (
                    <tr
                      key={userId}
                      className="border-b border-outline-variant/60 align-top font-body text-body-sm"
                    >
                      <td className="px-gutter-sm py-gutter-sm font-label text-label-md">
                        {user.name}
                      </td>
                      <td className="px-gutter-sm py-gutter-sm">{user.email}</td>
                      <td className="px-gutter-sm py-gutter-sm">
                        <Select
                          aria-label={`Role for ${user.name}`}
                          value={String(user.role ?? "viewer")}
                          onChange={(event) => void updateRole(user, event.target.value)}
                          disabled={busy !== null}
                        >
                          {ROLE_OPTIONS.map((option) => (
                            <option key={option.value} value={option.value}>
                              {option.label}
                            </option>
                          ))}
                        </Select>
                      </td>
                      <td className="px-gutter-sm py-gutter-sm">
                        <Badge variant={user.is_active ? "success" : "neutral"}>
                          {user.is_active ? "Active" : "Inactive"}
                        </Badge>
                      </td>
                      <td className="px-gutter-sm py-gutter-sm text-on-surface-variant">
                        {user.last_login_at ? formatDate(user.last_login_at) : "Never"}
                      </td>
                      <td className="px-gutter-sm py-gutter-sm">
                        <div className="flex flex-wrap gap-gutter-xs">
                          <Button
                            size="sm"
                            variant="secondary"
                            disabled={busy !== null}
                            onClick={() => void toggleActive(user)}
                          >
                            {user.is_active ? "Deactivate" : "Activate"}
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            disabled={busy !== null}
                            onClick={() => {
                              setResetTarget(resetTarget === userId ? null : userId);
                              setResetPassword("");
                            }}
                          >
                            Reset password
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            disabled={busy !== null || rowBusy}
                            onClick={() => void revokeSessions(user)}
                          >
                            Revoke sessions
                          </Button>
                        </div>
                        {resetTarget === userId ? (
                          <form
                            onSubmit={(event) => void submitReset(event, user)}
                            className="mt-gutter-sm flex flex-wrap items-end gap-gutter-sm rounded border border-outline-variant p-gutter-sm"
                          >
                            <FormField
                              id={`reset-password-${userId}`}
                              label="New password"
                              hint="At least 12 characters."
                              className="min-w-48 flex-1"
                            >
                              <Input
                                id={`reset-password-${userId}`}
                                type="password"
                                autoComplete="new-password"
                                minLength={12}
                                value={resetPassword}
                                onChange={(event) => setResetPassword(event.target.value)}
                                required
                                disabled={busy !== null}
                              />
                            </FormField>
                            <Button
                              type="submit"
                              size="sm"
                              disabled={busy !== null}
                            >
                              {busy === `reset-${userId}` ? "Resetting…" : "Save password"}
                            </Button>
                            <Button
                              type="button"
                              size="sm"
                              variant="ghost"
                              onClick={() => {
                                setResetTarget(null);
                                setResetPassword("");
                              }}
                              disabled={busy !== null}
                            >
                              Cancel
                            </Button>
                          </form>
                        ) : null}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
