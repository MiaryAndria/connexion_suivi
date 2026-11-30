import { useMutation, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { Card, CardHeader } from "../components/ui/Card";
import { ErrorState, Skeleton } from "../components/ui/Feedback";
import { Field, Input, PasswordInput, Select } from "../components/ui/Form";
import { useToast } from "../components/ui/Toast";
import { queryClient } from "../lib/queryClient";
import { apiErrorMessage } from "../services/api";
import { settingsService } from "../services/settingsService";

function fromResponse(data) {
  return {
    es_url: data.elastic.url,
    es_index_traffic: data.elastic.index_traffic,
    es_index_urls: data.elastic.index_urls,
    es_index_devices: data.elastic.index_devices,
    es_timestamp_field: data.elastic.timestamp_field,
    es_link_field: data.elastic.link_field,
    es_filiale_field: data.elastic.filiale_field,
    es_in_field: data.elastic.in_field,
    es_out_field: data.elastic.out_field,
    es_url_field: data.elastic.url_field,
    es_device_field: data.elastic.device_field,
    es_timeout_seconds: data.elastic.timeout_seconds,
    es_verify_ssl: data.elastic.verify_ssl,
    es_demo_fallback: data.elastic.demo_fallback,
    refresh_interval_seconds: data.sync.refresh_interval_seconds,
  };
}

function toRows(mapping) {
  return Object.entries(mapping ?? {}).map(([raw, label]) => ({ raw, label }));
}

function toColorRows(mapping) {
  return Object.entries(mapping ?? {}).map(([name, color]) => ({ name, color }));
}

function colorRowsToMap(rows) {
  const result = {};
  for (const row of rows) {
    const name = row.name.trim();
    if (name && /^#[0-9A-Fa-f]{6}$/.test(row.color.trim())) {
      result[name] = row.color.trim();
    }
  }
  return result;
}

function rowsToMap(rows) {
  const result = {};
  for (const row of rows) {
    const raw = row.raw.trim();
    if (raw) result[raw] = row.label.trim() || raw;
  }
  return result;
}

function ColorEditor({ rows, onChange, onAdd, onRemove }) {
  return (
    <div>
      <p className="text-sm font-semibold text-ink">Couleurs des courbes (sorties)</p>
      <p className="text-[11px] text-muted">
        Une couleur par sortie affichée dans le graphique de trafic. Format #RRGGBB.
      </p>
      <div className="mt-2 space-y-2">
        {rows.map((row, index) => (
          <div key={index} className="flex items-center gap-2">
            <Input
              value={row.name}
              placeholder="libellé (ex. Orange)"
              onChange={(event) => onChange(index, "name", event.target.value)}
            />
            <input
              type="color"
              aria-label={`Couleur de ${row.name || "la sortie"}`}
              value={/^#[0-9A-Fa-f]{6}$/.test(row.color) ? row.color : "#3B82F6"}
              onChange={(event) => onChange(index, "color", event.target.value)}
              className="h-9 w-12 shrink-0 cursor-pointer rounded-lg border border-line bg-surface-alt p-0.5"
            />
            <Input
              value={row.color}
              placeholder="#RRGGBB"
              className="w-28 shrink-0 font-mono text-xs"
              onChange={(event) => onChange(index, "color", event.target.value)}
            />
            <button
              type="button"
              className="btn-ghost shrink-0 px-2 py-1.5 text-xs"
              onClick={() => onRemove(index)}
              aria-label="Supprimer cette couleur"
            >
              ✕
            </button>
          </div>
        ))}
      </div>
      <button type="button" className="btn-ghost mt-2 px-2.5 py-1 text-xs" onClick={onAdd}>
        + Ajouter une couleur
      </button>
    </div>
  );
}

function MappingEditor({ title, hint, rows, onChange, onAdd, onRemove }) {
  return (
    <div>
      <p className="text-sm font-semibold text-ink">{title}</p>
      <p className="text-[11px] text-muted">{hint}</p>
      <div className="mt-2 space-y-2">
        {rows.map((row, index) => (
          <div key={index} className="flex items-center gap-2">
            <Input
              value={row.raw}
              placeholder="valeur ES (ex. port1, VPN*)"
              onChange={(event) => onChange(index, "raw", event.target.value)}
            />
            <span className="shrink-0 text-xs text-muted">→</span>
            <Input
              value={row.label}
              placeholder="libellé affiché"
              onChange={(event) => onChange(index, "label", event.target.value)}
            />
            <button
              type="button"
              className="btn-ghost shrink-0 px-2 py-1.5 text-xs"
              onClick={() => onRemove(index)}
              aria-label="Supprimer cette correspondance"
            >
              ✕
            </button>
          </div>
        ))}
      </div>
      <button type="button" className="btn-ghost mt-2 px-2.5 py-1 text-xs" onClick={onAdd}>
        + Ajouter une correspondance
      </button>
    </div>
  );
}

export function Backoffice() {
  const toast = useToast();
  const [form, setForm] = useState(null);
  const [apiKey, setApiKey] = useState("");
  const [checkResult, setCheckResult] = useState(null);
  const [linkRows, setLinkRows] = useState([]);
  const [colorRows, setColorRows] = useState([]);

  const settingsQuery = useQuery({
    queryKey: ["settings"],
    queryFn: () => settingsService.getSettings(),
  });

  useEffect(() => {
    if (settingsQuery.data) {
      setForm(fromResponse(settingsQuery.data));
      setLinkRows(toRows(settingsQuery.data.labels.link));
      setColorRows(toColorRows(settingsQuery.data.labels.link_colors));
    }
  }, [settingsQuery.data]);

  const saveMutation = useMutation({
    mutationFn: (payload) => settingsService.updateSettings(payload),
    onSuccess: (data) => {
      setForm(fromResponse(data));
      setLinkRows(toRows(data.labels.link));
      setColorRows(toColorRows(data.labels.link_colors));
      setApiKey("");
      queryClient.invalidateQueries({ queryKey: ["settings-public"] });
      queryClient.invalidateQueries({ queryKey: ["settings"] });
      queryClient.invalidateQueries({ queryKey: ["traffic-timeseries"] });
      queryClient.invalidateQueries({ queryKey: ["traffic-summary"] });
      queryClient.invalidateQueries({ queryKey: ["traffic-filiales"] });
      queryClient.invalidateQueries({ queryKey: ["top-devices"] });
      toast.push("Paramètres enregistrés.", "success");
    },
    onError: (error) => toast.push(apiErrorMessage(error), "error"),
  });

  const checkMutation = useMutation({
    mutationFn: (payload) => settingsService.checkElasticsearch(payload),
    onSuccess: (data) => {
      setCheckResult(data);
      toast.push(data.message, data.ok ? "success" : "error");
    },
    onError: (error) => {
      const message = apiErrorMessage(error);
      setCheckResult({ ok: false, message, details: [] });
      toast.push(message, "error");
    },
  });

  function update(key, value) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  function currentPayload() {
    const payload = {
      ...form,
      label_mapping: {
        link: rowsToMap(linkRows),
        link_colors: colorRowsToMap(colorRows),
      },
    };
    if (apiKey.trim()) payload.es_api_key = apiKey.trim();
    return payload;
  }

  function submit(event) {
    event.preventDefault();
    if (!form) return;
    saveMutation.mutate(currentPayload());
  }

  if (settingsQuery.isLoading || !form) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-[420px]" />
      </div>
    );
  }

  if (settingsQuery.isError) {
    return (
      <Card>
        <ErrorState
          message={apiErrorMessage(settingsQuery.error)}
          onRetry={() => settingsQuery.refetch()}
        />
      </Card>
    );
  }

  return (
    <form className="space-y-5" onSubmit={submit}>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-ink">Backoffice</h1>
          <p className="mt-0.5 text-sm text-muted">
            Connexion Elasticsearch et paramètres de synchronisation.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className="btn-ghost"
            disabled={checkMutation.isPending}
            onClick={() => checkMutation.mutate(currentPayload())}
          >
            {checkMutation.isPending ? "Test en cours…" : "Tester la connexion"}
          </button>
          <button type="submit" className="btn-primary" disabled={saveMutation.isPending}>
            {saveMutation.isPending ? "Enregistrement…" : "Enregistrer"}
          </button>
        </div>
      </div>

      {checkResult ? (
        <div
          className={
            checkResult.ok
              ? "rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-200"
              : "rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-300"
          }
        >
          <p className="font-medium">{checkResult.message}</p>
          {checkResult.details?.length ? (
            <ul className="mt-1 list-inside list-disc text-xs">
              {checkResult.details.map((detail) => (
                <li key={detail}>{detail}</li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}

      <Card>
        <CardHeader
          title="Elasticsearch"
          subtitle="Source unique des données — aucun historique n'est stocké en base."
        />
        <div className="grid gap-4 p-5 sm:grid-cols-2 xl:grid-cols-3">
          <Field label="URL du cluster" required className="sm:col-span-2">
            <Input
              value={form.es_url}
              onChange={(event) => update("es_url", event.target.value)}
              placeholder="http://172.27.28.20:9200"
            />
          </Field>

          <Field
            label="Clé API"
            hint={
              settingsQuery.data?.elastic.api_key_set
                ? `Clé enregistrée (${settingsQuery.data.elastic.api_key_masked}). Laisser vide pour la conserver.`
                : "Aucune clé enregistrée."
            }
          >
            <PasswordInput
              value={apiKey}
              onChange={(event) => setApiKey(event.target.value)}
              placeholder="ApiKey …"
              autoComplete="off"
            />
          </Field>

          <Field label="Index trafic">
            <Input
              value={form.es_index_traffic}
              onChange={(event) => update("es_index_traffic", event.target.value)}
            />
          </Field>
          <Field label="Index URL">
            <Input
              value={form.es_index_urls}
              onChange={(event) => update("es_index_urls", event.target.value)}
            />
          </Field>
          <Field label="Index équipements">
            <Input
              value={form.es_index_devices}
              onChange={(event) => update("es_index_devices", event.target.value)}
            />
          </Field>

          <Field label="Champ horodatage">
            <Input
              value={form.es_timestamp_field}
              onChange={(event) => update("es_timestamp_field", event.target.value)}
            />
          </Field>
          <Field label="Champ sortie (lien)">
            <Input
              value={form.es_link_field}
              onChange={(event) => update("es_link_field", event.target.value)}
            />
          </Field>
          <Field label="Champ filiale">
            <Input
              value={form.es_filiale_field}
              onChange={(event) => update("es_filiale_field", event.target.value)}
            />
          </Field>
          <Field label="Champ trafic entrant">
            <Input
              value={form.es_in_field}
              onChange={(event) => update("es_in_field", event.target.value)}
            />
          </Field>
          <Field label="Champ trafic sortant">
            <Input
              value={form.es_out_field}
              onChange={(event) => update("es_out_field", event.target.value)}
            />
          </Field>
          <Field label="Champ URL">
            <Input
              value={form.es_url_field}
              onChange={(event) => update("es_url_field", event.target.value)}
            />
          </Field>
          <Field label="Champ équipement">
            <Input
              value={form.es_device_field}
              onChange={(event) => update("es_device_field", event.target.value)}
            />
          </Field>
          <Field label="Délai d'expiration (s)" hint="Entre 1 et 60 secondes.">
            <Input
              type="number"
              min={1}
              max={60}
              step={1}
              value={form.es_timeout_seconds}
              onChange={(event) =>
                update("es_timeout_seconds", Number(event.target.value))
              }
            />
          </Field>

          <label className="flex items-start gap-2 self-end text-sm sm:col-span-2">
            <input
              type="checkbox"
              className="mt-0.5 h-4 w-4 rounded border-line bg-surface-alt text-brand-600 focus:ring-2 focus:ring-brand-500/30"
              checked={form.es_demo_fallback}
              onChange={(event) => update("es_demo_fallback", event.target.checked)}
            />
            <span>
              <span className="font-medium text-ink">Repli démonstration</span>
              <span className="block text-[11px] text-muted">
                Désactivé : seules les données réelles sont affichées (erreur 503 si
                Elasticsearch est indisponible).
              </span>
            </span>
          </label>
        </div>
      </Card>

      <Card>
        <CardHeader
          title="Correspondance des sorties"
          subtitle="Interfaces Fortinet (port1, port2, port3, port16, VPN*) → nom affiché dans les graphiques. Un astérisque en fin de clé agit comme préfixe."
        />
        <div className="p-5">
          <MappingEditor
            title="Sorties"
            hint="Interfaces Fortinet : port1, port2, port3, port16, VPN*…"
            rows={linkRows}
            onChange={(index, field, value) =>
              setLinkRows((current) =>
                current.map((row, i) => (i === index ? { ...row, [field]: value } : row)),
              )
            }
            onAdd={() => setLinkRows((current) => [...current, { raw: "", label: "" }])}
            onRemove={(index) =>
              setLinkRows((current) => current.filter((_, i) => i !== index))
            }
          />
          <div className="mt-5 border-t border-line pt-4">
            <ColorEditor
              rows={colorRows}
              onChange={(index, field, value) =>
                setColorRows((current) =>
                  current.map((row, i) => (i === index ? { ...row, [field]: value } : row)),
                )
              }
              onAdd={() =>
                setColorRows((current) => [...current, { name: "", color: "#3B82F6" }])
              }
              onRemove={(index) =>
                setColorRows((current) => current.filter((_, i) => i !== index))
              }
            />
          </div>

          <p className="mt-4 border-t border-line pt-3 text-[11px] text-muted">
            Les filiales, elles, ne se règlent plus ici : elles viennent du
            référentiel <span className="font-mono">reseaux_filiales.csv</span>{" "}
            (réseaux IP par filiale).
          </p>
        </div>
      </Card>

      <Card>
        <CardHeader
          title="Synchronisation"
          subtitle="Fréquence d'actualisation des tableaux de bord côté frontend."
        />
        <div className="grid gap-4 p-5 sm:grid-cols-2 xl:grid-cols-3">
          <Field
            label="Intervalle d'actualisation"
            hint="Entre 5 et 300 secondes."
          >
            <Input
              type="text"
              value={form.refresh_interval_seconds}
              onChange={(event) =>
                update("refresh_interval_seconds", Number(event.target.value))
              }
            />
          </Field>
        </div>
      </Card>
    </form>
  );
}
