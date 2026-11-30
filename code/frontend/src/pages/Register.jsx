import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { Field, Input, PasswordInput } from "../components/ui/Form";
import { useAuth } from "../hooks/useAuth";
import { apiErrorMessage } from "../services/api";

export function Register() {
  const { user, loading, register } = useAuth();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!loading && user) navigate("/", { replace: true });
  }, [loading, user, navigate]);

  async function handleSubmit(event) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      // Les règles (nom, longueur du mot de passe, confirmation) sont
      // vérifiées par le backend : le frontend ne fait que consommer l'API.
      await register(fullName, email.trim(), password, confirm);
      navigate("/", { replace: true });
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-full items-center justify-center bg-canvas px-5 py-12">
      <div className="w-full max-w-md">
        <div className="mb-8 flex items-center gap-2">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-700 text-sm font-bold text-white">
            F
          </div>
          <div>
            <p className="text-sm font-semibold text-ink">FAI Monitoring</p>
            <p className="text-xs text-muted">Zital · Réseau</p>
          </div>
        </div>

        <h1 className="text-xl font-semibold text-ink">Créer un compte</h1>
        <p className="mt-1 text-sm text-muted">
          Un compte lecteur vous donne accès aux tableaux de bord de trafic.
        </p>

        <form className="mt-6 space-y-4" onSubmit={handleSubmit}>
          <Field label="Nom complet" required>
            <Input
              value={fullName}
              autoComplete="name"
              onChange={(event) => setFullName(event.target.value)}
              required
            />
          </Field>

          <Field label="Adresse e-mail" required>
            <Input
              type="email"
              autoComplete="username"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
            />
          </Field>

          <Field label="Mot de passe" required hint="8 caractères minimum.">
            <PasswordInput
              autoComplete="new-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
          </Field>

          <Field label="Confirmer le mot de passe" required>
            <PasswordInput
              autoComplete="new-password"
              value={confirm}
              onChange={(event) => setConfirm(event.target.value)}
              required
            />
          </Field>

          {error ? (
            <p className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-300">
              {error}
            </p>
          ) : null}

          <button type="submit" className="btn-primary w-full" disabled={submitting}>
            {submitting ? "Création…" : "Créer mon compte"}
          </button>
        </form>

        <p className="mt-4 text-center text-sm text-muted">
          Déjà inscrit ?{" "}
          <Link to="/login" className="font-medium text-brand-500 hover:underline">
            Se connecter
          </Link>
        </p>
      </div>
    </div>
  );
}
