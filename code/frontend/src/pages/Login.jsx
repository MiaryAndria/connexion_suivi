import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { Field, Input, PasswordInput } from "../components/ui/Form";
import { useAuth } from "../hooks/useAuth";
import { apiErrorMessage } from "../services/api";

export function Login() {
  const { user, loading, login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("admin@zital.mg");
  const [password, setPassword] = useState("Admin@1234");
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
      await login(email.trim(), password);
      navigate("/", { replace: true });
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="grid min-h-full lg:grid-cols-[1.1fr_1fr]">
      <div className="relative hidden flex-col justify-between bg-brand-900 p-10 text-white lg:flex">
        <div className="flex items-center gap-2">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-white/15 text-sm font-bold">
            F
          </div>
          <div>
            <p className="text-sm font-semibold">FAI Monitoring</p>
            <p className="text-xs text-white/70">Zital · Supervision du trafic</p>
          </div>
        </div>

        <div className="max-w-md">
          <h1 className="text-3xl font-semibold leading-tight">
            Toutes vos sorties réseau, en un seul écran.
          </h1>
          <p className="mt-4 text-sm leading-relaxed text-white/75">
            Trafic SFI, YAS, Orange, Starlink et VPN, répartition par filiale,
            top des URL et des équipements les plus consommateurs.
          </p>
          <div className="mt-8 grid grid-cols-3 gap-4 text-xs">
            <div>
              <p className="text-lg font-semibold">5</p>
              <p className="text-white/60">sorties suivies</p>
            </div>
            <div>
              <p className="text-lg font-semibold">Temps réel</p>
              <p className="text-white/60">jusqu'à maintenant</p>
            </div>
            <div>
              <p className="text-lg font-semibold">ES</p>
              <p className="text-white/60">source des données</p>
            </div>
          </div>
        </div>

        <p className="text-[11px] text-white/50">
          Accès réservé au personnel habilité. Toute connexion est journalisée.
        </p>
      </div>

      <div className="flex items-center justify-center bg-canvas px-5 py-12">
        <div className="w-full max-w-sm">
          <div className="mb-8 lg:hidden">
            <div className="flex items-center gap-2">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-700 text-sm font-bold text-white">
                F
              </div>
              <div>
                <p className="text-sm font-semibold text-ink">FAI Monitoring</p>
                <p className="text-xs text-muted">Zital · Réseau</p>
              </div>
            </div>
          </div>

          <h2 className="text-xl font-semibold text-ink">Connexion</h2>
          <p className="mt-1 text-sm text-muted">
            Identifiez-vous pour accéder au tableau de bord.
          </p>

          <form className="mt-6 space-y-4" onSubmit={handleSubmit}>
            <Field label="Adresse e-mail" required>
              <Input
                type="email"
                autoComplete="username"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="prenom.nom@zital.mg"
                required
              />
            </Field>

            <Field label="Mot de passe" required>
              <PasswordInput
                autoComplete="current-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                required
              />
            </Field>

            {error ? (
              <p className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-300">
                {error}
              </p>
            ) : null}

            <button type="submit" className="btn-primary w-full" disabled={submitting}>
              {submitting ? "Connexion…" : "Se connecter"}
            </button>
          </form>

          <p className="mt-4 text-center text-sm text-muted">
            Pas encore de compte ?{" "}
            <Link to="/register" className="font-medium text-brand-500 hover:underline">
              Créer un compte
            </Link>
          </p>

          <div className="mt-6 rounded-lg border border-line bg-surface p-3 text-xs text-muted">
            <p className="font-semibold text-ink">Comptes de démonstration</p>
            <p className="mt-1">admin@zital.mg / Admin@1234</p>
            <p>lecteur@zital.mg / Zital@1234</p>
          </div>
        </div>
      </div>
    </div>
  );
}
