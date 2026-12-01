import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { Badge } from "../components/ui/Badge";
import { Card, CardHeader } from "../components/ui/Card";
import { EmptyState, ErrorState } from "../components/ui/Feedback";
import { Input, PasswordInput, Select } from "../components/ui/Form";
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

function PasswordResetForm({ user, onDone, onCancel }) {
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState("");

  const mutation = useMutation({
    mutationFn: () => usersService.resetPassword(user.id, password, confirm),
    onSuccess: () => onDone(),
    onError: (err) => setError(apiErrorMessage(err)),
  });

  return (
    <div className="rounded-lg border border-line bg-surface-alt p-3">
      <p className="mb-2 text-xs font-semibold text-ink">
        Nouveau mot de passe pour {user.email}
      </p>
      <div className="grid gap-2 sm:grid-cols-2">
        <PasswordInput
          placeholder="Nouveau mot de passe (8 caractères min.)"
          value={password}
          autoComplete="new-password"
          onChange={(event) => {
            setPassword(event.target.value);
            setError("");
          }}
        />
        <PasswordInput
          placeholder="Confirmer"
          value={confirm}
          autoComplete="new-password"
          onChange={(event) => {
            setConfirm(event.target.value);
            setError("");
          }}
        />
      </div>
      {error ? <p className="mt-2 text-xs text-red-300">{error}</p> : null}
      <div className="mt-2 flex gap-2">
        <button
          type="button"
          className="btn-primary px-3 py-1.5 text-xs"
          disabled={mutation.isPending || password.length < 8}
          onClick={() => mutation.mutate()}
        >
          {mutation.isPending ? "Enregistrement…" : "Enregistrer"}
        </button>
        <button type="button" className="btn-ghost px-3 py-1.5 text-xs" onClick={onCancel}>
          Annuler
        </button>
      </div>
    </div>
  );
}

export function Users() {
  const queryClient = useQueryClient();
  const { user: currentUser } = useAuth();
  const currentUserId = currentUser?.id ?? null;
  const [resetting, setResetting] = useState(null);
  const [rowError, setRowError] = useState("");
  const [notice, setNotice] = useState("");

  const usersQuery = useQuery({
    queryKey: ["users"],
    queryFn: () => usersService.list(),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, payload }) => usersService.update(id, payload),
    onSuccess: (updated) => {
      setRowError("");
      setNotice(`Compte ${updated.email} mis à jour.`);
      queryClient.invalidateQueries({ queryKey: ["users"] });
    },
    onError: (err) => setRowError(apiErrorMessage(err)),
  });

  const deleteMutation = useMutation({
    mutationFn: (user) => usersService.remove(user.id),
    onSuccess: (_, user) => {
      setRowError("");
      setNotice(`Compte ${user.email} supprimé.`);
      queryClient.invalidateQueries({ queryKey: ["users"] });
    },
    onError: (err) => setRowError(apiErrorMessage(err)),
  });

  const users = usersQuery.data ?? [];
  const adminCount = users.filter((user) => user.role === "admin" && user.is_active).length;

  function change(user, payload) {
    setNotice("");
    updateMutation.mutate({ id: user.id, payload });
  }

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
          Rôles et mots de passe des comptes. Un lecteur n'a accès qu'à la consultation ;
          le backoffice et cette page sont réservés aux administrateurs.
        </p>
      </div>

      {rowError ? (
        <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-sm text-red-200">
          {rowError}
        </div>
      ) : null}
      {notice ? (
        <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-200">
          {notice}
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
                    <th className="th w-56 text-right">Actions</th>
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

                      return [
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
                              onChange={(role) => change(user, { role })}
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
                              <button
                                type="button"
                                className="btn-ghost px-2.5 py-1 text-xs"
                                onClick={() =>
                                  setResetting(resetting === user.id ? null : user.id)
                                }
                              >
                                Mot de passe
                              </button>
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
                                  change(user, { is_active: !user.is_active })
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
                        </tr>,
                        resetting === user.id ? (
                          <tr key={`${user.id}-reset`}>
                            <td className="td pb-3" colSpan={5}>
                              <PasswordResetForm
                                user={user}
                                onCancel={() => setResetting(null)}
                                onDone={() => {
                                  setResetting(null);
                                  setNotice(`Mot de passe réinitialisé pour ${user.email}.`);
                                }}
                              />
                            </td>
                          </tr>
                        ) : null,
                      ];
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
