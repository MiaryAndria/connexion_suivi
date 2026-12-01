import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { Badge } from "../components/ui/Badge";
import { Card, CardHeader } from "../components/ui/Card";
import { ErrorState } from "../components/ui/Feedback";
import { Field, Input, PasswordInput, Select } from "../components/ui/Form";
import { LoadingBar } from "../components/ui/LoadingBar";
import { fmtFullDateTime } from "../lib/format";
import { apiErrorMessage } from "../services/api";
import { usersService } from "../services/usersService";

const ROLE_LABELS = { admin: "Administrateur", lecteur: "Lecteur" };

export function UserEdit() {
  const { id } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const userQuery = useQuery({
    queryKey: ["user", id],
    queryFn: () => usersService.get(id),
  });

  const [fullName, setFullName] = useState(null);
  const [role, setRole] = useState(null);
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [adminPassword, setAdminPassword] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const user = userQuery.data;

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");

    if (!adminPassword) {
      setError("Votre mot de passe administrateur est requis pour confirmer.");
      return;
    }
    if (newPassword && newPassword !== confirmPassword) {
      setError("Les deux mots de passe ne correspondent pas.");
      return;
    }
    if (newPassword && newPassword.length < 8) {
      setError("Le nouveau mot de passe doit contenir au moins 8 caractères.");
      return;
    }

    setSaving(true);
    try {
      await usersService.updateProfile(id, {
        fullName: fullName ?? user.full_name,
        role: role ?? user.role,
        newPassword,
        confirmPassword,
        adminPassword,
      });
      queryClient.invalidateQueries({ queryKey: ["users"] });
      queryClient.invalidateQueries({ queryKey: ["user", id] });
      navigate("/utilisateurs", { replace: true });
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  if (userQuery.isError) {
    return (
      <div className="space-y-4">
        <Link to="/utilisateurs" className="text-xs font-medium text-brand-500 hover:underline">
          ← Retour aux utilisateurs
        </Link>
        <Card>
          <ErrorState
            message={apiErrorMessage(userQuery.error)}
            onRetry={() => userQuery.refetch()}
          />
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div>
        <Link to="/utilisateurs" className="text-xs font-medium text-brand-500 hover:underline">
          ← Retour aux utilisateurs
        </Link>
        <h1 className="mt-1 text-xl font-semibold text-ink">Modifier le compte</h1>
        <p className="mt-0.5 text-sm text-muted">
          Nom et mot de passe. Chaque enregistrement demande votre mot de passe
          administrateur.
        </p>
      </div>

      <LoadingBar active={userQuery.isLoading} />

      {user ? (
        <Card>
          <CardHeader
            title={user.email}
            subtitle={
              user.last_login_at
                ? `Dernière connexion : ${fmtFullDateTime(user.last_login_at)}`
                : "Jamais connecté"
            }
            actions={
              <Badge tone={user.is_active ? "green" : "neutral"}>
                {user.is_active ? "Actif" : "Désactivé"}
              </Badge>
            }
          />

          <form className="space-y-5 px-5 py-4" onSubmit={handleSubmit}>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Nom affiché" required>
                <Input
                  value={fullName ?? user.full_name}
                  onChange={(event) => {
                    setFullName(event.target.value);
                    setError("");
                  }}
                  required
                />
              </Field>
              <Field label="Adresse e-mail" hint="Non modifiable">
                <Input value={user.email} disabled />
              </Field>
              <Field label="Rôle" hint="Un lecteur n'accède pas au backoffice">
                <Select
                  value={role ?? user.role}
                  onChange={(event) => {
                    setRole(event.target.value);
                    setError("");
                  }}
                >
                  {Object.entries(ROLE_LABELS).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </Select>
              </Field>
            </div>

            <div className="border-t border-line pt-4">
              <p className="mb-1 text-sm font-semibold text-ink">Mot de passe</p>
              <p className="mb-3 text-[11px] text-muted">
                Laissez vide pour conserver le mot de passe actuel.
              </p>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Nouveau mot de passe">
                  <PasswordInput
                    value={newPassword}
                    autoComplete="new-password"
                    placeholder="8 caractères minimum"
                    onChange={(event) => {
                      setNewPassword(event.target.value);
                      setError("");
                    }}
                  />
                </Field>
                <Field label="Confirmer le mot de passe">
                  <PasswordInput
                    value={confirmPassword}
                    autoComplete="new-password"
                    onChange={(event) => {
                      setConfirmPassword(event.target.value);
                      setError("");
                    }}
                  />
                </Field>
              </div>
            </div>

            <div className="border-t border-line pt-4">
              <Field
                label="Votre mot de passe administrateur"
                required
                hint="Requis pour confirmer la modification."
              >
                <PasswordInput
                  value={adminPassword}
                  autoComplete="current-password"
                  onChange={(event) => {
                    setAdminPassword(event.target.value);
                    setError("");
                  }}
                  required
                />
              </Field>
            </div>

            {error ? (
              <p className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-300">
                {error}
              </p>
            ) : null}

            <div className="flex gap-2">
              <button type="submit" className="btn-primary" disabled={saving}>
                {saving ? "Enregistrement…" : "Enregistrer"}
              </button>
              <button
                type="button"
                className="btn-ghost"
                onClick={() => navigate("/utilisateurs")}
              >
                Annuler
              </button>
            </div>
          </form>
        </Card>
      ) : null}
    </div>
  );
}
