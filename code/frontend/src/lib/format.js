const numberFormat = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 });

export function fmtNumber(value, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return new Intl.NumberFormat("fr-FR", {
    minimumFractionDigits: 0,
    maximumFractionDigits: digits,
  }).format(value);
}

export function fmtGb(gb) {
  if (gb === null || gb === undefined || Number.isNaN(gb)) return "—";
  if (gb >= 1000) return `${fmtNumber(gb / 1000, 2)} To`;
  if (gb >= 1) return `${fmtNumber(gb, 1)} Go`;
  return `${fmtNumber(gb * 1000, 0)} Mo`;
}

export function fmtMbps(value) {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return `${fmtNumber(value, 1)} Mbps`;
}

export function fmtInt(value) {
  if (value === null || value === undefined) return "—";
  return numberFormat.format(value);
}

export function fmtDateTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString("fr-FR", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function fmtAxis(value, interval) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  if (interval === "1d") {
    return date.toLocaleDateString("fr-FR", {
      day: "2-digit",
      month: "2-digit",
      year: "2-digit",
    });
  }
  // Sur une fenêtre courte, l'heure seule suffit ; au-delà, le jour évite
  // l'ambiguïté.
  if (interval === "1m" || interval === "5m" || interval === "15m" || interval === "30m") {
    return date.toLocaleTimeString("fr-FR", {
      hour: "2-digit",
      minute: "2-digit",
    });
  }
  return date.toLocaleString("fr-FR", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function fmtFullDateTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString("fr-FR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function fmtPeriod(start, end) {
  if (!start || !end) return "";
  return `du ${fmtFullDateTime(start)} au ${fmtFullDateTime(end)}`;
}

export function fmtPct(value) {
  if (value === null || value === undefined) return "—";
  return `${fmtNumber(value, 1)} %`;
}

export const roleLabels = {
  admin: "Administrateur",
  lecteur: "Lecteur",
};

export const directionLabels = {
  in: "Trafic entrant",
  out: "Trafic sortant",
  total: "Total (entrant + sortant)",
};

export function isoFromLocal(value) {
  if (!value) return undefined;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return undefined;
  return date.toISOString();
}
