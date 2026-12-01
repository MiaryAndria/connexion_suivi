import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";

import { Badge } from "../components/ui/Badge";
import { Card, CardHeader } from "../components/ui/Card";
import { EmptyState, ErrorState } from "../components/ui/Feedback";
import { PasswordInput, Select } from "../components/ui/Form";
import { LoadingBar } from "../components/ui/LoadingBar";
import { fmtFullDateTime } from "../lib/format";
import { useAuth } from "../hooks/useAuth";
import { apiErrorMessage } from "../services/api";
import { authService } from "../services/authService";
import { usersService } from "../services/usersService";

const ROLE_LABELS = { admin: "Administrateur", lecteur: "Lecteur" };

function Roles({ user, onChange, disabled, saving }) {
  return (
    <Select
      value={user.role}
      disabled={disabled || saving}
      onChange={(event) => onChange(event.target.value)}
      aria-label={`Rôle de ${user.email}`}
    >
      {Object.entries(ROLE_LABELS).map(([value, label]) => (
        <option key={value} value={value}>
          {label}
        </option>
      ))}
    </Select>
  );
}

export function Users() {
  const queryClient = useQueryClient();
  const { user: currentUser } = useAuth();
  const currentUserId = currentUser?.id ?? null;

  const usersQuery = useQuery({
    queryKey: ["users"],
    queryFn: () => usersService.list(),
  });

  function refresh() {
    queryClient.invalidateQueries({ queryKey: ["users"] });
  }

  const updateMutation = useMutation({
    mutationFn: ({ id, payload }) => usersService.update(id, payload),
    onSuccess: refresh,
  });

  const deleteMutation = useMutation({
    mutationFn: (user) => usersService.remove(user.id),
    onSuccess: refresh,
  });

  const users = usersQuery.data ?? [];
  const adminCount = users.filter((u) => u.role === "admin" && u.is_active).length;
  const error = updateMutation.error ?? deleteMutation.error;

  function confirmDelete(user) {
    const ok = window.confirm(
      `Supprimer définitivement le compte ${user.email} ?\n\n` +
        "Cette action est irréversible et ferme ses sessions ouvertes.",
    );
    if (ok) deleteMutation.mutate(user);
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold text-ink">Utilisateurs</h1>
        <p className="mt-0.5 text-sm text-muted">
          Rôles et activation des comptes. Le nom et le mot de passe se modifient
          depuis la fiche de chaque utilisateur.
        </p>
      </div>

      {error ? (
        <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-sm text-red-200">
          {apiErrorMessage(error)}
        </div>
      ) : null}

      <Card>
        <CardHeader
          title="Comptes"
          subtitle={`${users.length} compte(s) · ${adminCount} administrateur(s) actif(s)`}
        />
        {usersQuery.isError ? (
          <ErrorState
            message={apiErrorMessage(usersQuery.error)}
            onRetry={() => usersQuery.refetch()}
          />
        ) : (
          <>
            <LoadingBar active={usersQuery.isLoading} />
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr>
                    <th className="th">Utilisateur</th>
                    <th className="th w-44">Rôle</th>
                    <th className="th w-32">État</th>
                    <th className="th w-40">Dernière connexion</th>
                    <th className="th w-64 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {usersQuery.isLoading ? (
                    Array.from({ length: 3 }).map((_, index) => (
                      <tr key={index}>
                        <td className="td" colSpan={5}>
                          <div className="h-4 w-full animate-pulse rounded bg-surface-hover" />
                        </td>
                      </tr>
                    ))
                  ) : users.length === 0 ? (
                    <tr>
                      <td className="td" colSpan={5}>
                        <EmptyState title="Aucun compte" description="La liste est vide." />
                      </td>
                    </tr>
                  ) : (
                    users.map((user) => {
                      const isLastAdmin =
                        user.role === "admin" && user.is_active && adminCount <= 1;
                      const busy =
                        updateMutation.isPending &&
                        updateMutation.variables?.id === user.id;
                      const deleting =
                        deleteMutation.isPending &&
                        deleteMutation.variables?.id === user.id;

                      return (
                        <tr key={user.id} className="align-top">
                          <td className="td">
                            <span className="block font-medium text-ink">
                              {user.full_name}
                            </span>
                            <span className="block truncate text-[11px] text-muted">
                              {user.email}
                            </span>
                          </td>
                          <td className="td">
                            <Roles
                              user={user}
                              saving={busy}
                              disabled={isLastAdmin}
                              onChange={(role) =>
                                updateMutation.mutate({ id: user.id, payload: { role } })
                              }
                            />
                          </td>
                          <td className="td">
                            <Badge tone={user.is_active ? "green" : "neutral"}>
                              {user.is_active ? "Actif" : "Désactivé"}
                            </Badge>
                          </td>
                          <td className="td whitespace-nowrap text-xs text-muted">
                            {user.last_login_at
                              ? fmtFullDateTime(user.last_login_at)
                              : "Jamais"}
                          </td>
                          <td className="td text-right">
                            <div className="flex justify-end gap-2">
                              <Link
                                to={`/utilisateurs/${user.id}`}
                                className="btn-ghost px-2.5 py-1 text-xs"
                              >
                                Modifier
                              </Link>
                              <button
                                type="button"
                                className="btn-ghost px-2.5 py-1 text-xs"
                                disabled={busy || isLastAdmin}
                                title={
                                  isLastAdmin
                                    ? "Dernier administrateur actif : désactivation impossible"
                                    : undefined
                                }
                                onClick={() =>
                                  updateMutation.mutate({
                                    id: user.id,
                                    payload: { is_active: !user.is_active },
                                  })
                                }
                              >
                                {user.is_active ? "Désactiver" : "Réactiver"}
                              </button>
                              <button
                                type="button"
                                className="btn-ghost px-2.5 py-1 text-xs text-red-300 hover:bg-red-500/10"
                                disabled={
                                  deleting || isLastAdmin || user.id === currentUserId
                                }
                                title={
                                  user.id === currentUserId
                                    ? "Impossible de supprimer votre propre compte"
                                    : isLastAdmin
                                      ? "Dernier administrateur actif : suppression impossible"
                                      : "Supprimer définitivement ce compte"
                                }
                                onClick={() => confirmDelete(user)}
                              >
                                {deleting ? "Suppression…" : "Supprimer"}
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </>
        )}
      </Card>

      <Card>
        <CardHeader
          title="Mon mot de passe"
          subtitle="Changez le mot de passe de votre propre compte."
        />
        <ChangeOwnPassword />
      </Card>
    </div>
  );
}

function ChangeOwnPassword() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);

  const mutation = useMutation({
    mutationFn: () => authService.changePassword(current, next, confirm),
    onSuccess: () => {
      setDone(true);
      setError("");
      setCurrent("");
      setNext("");
      setConfirm("");
    },
    onError: (err) => {
      setDone(false);
      setError(apiErrorMessage(err));
    },
  });

  return (
    <div className="grid gap-3 px-5 py-4 sm:grid-cols-3">
      <PasswordInput
        placeholder="Mot de passe actuel"
        value={current}
        autoComplete="current-password"
        onChange={(event) => {
          setCurrent(event.target.value);
          setDone(false);
        }}
      />
      <PasswordInput
        placeholder="Nouveau mot de passe (8 min.)"
        value={next}
        autoComplete="new-password"
        onChange={(event) => {
          setNext(event.target.value);
          setDone(false);
        }}
      />
      <PasswordInput
        placeholder="Confirmer"
        value={confirm}
        autoComplete="new-password"
        onChange={(event) => {
          setConfirm(event.target.value);
          setDone(false);
        }}
      />
      <div className="sm:col-span-3">
        {error ? <p className="mb-2 text-xs text-red-300">{error}</p> : null}
        {done ? (
          <p className="mb-2 text-xs text-emerald-300">
            Mot de passe modifié. Vos autres sessions ont été fermées.
          </p>
        ) : null}
        <button
          type="button"
          className="btn-primary"
          disabled={mutation.isPending || next.length < 8 || !current}
          onClick={() => mutation.mutate()}
        >
          {mutation.isPending ? "Enregistrement…" : "Changer mon mot de passe"}
        </button>
      </div>
    </div>
  );
}
