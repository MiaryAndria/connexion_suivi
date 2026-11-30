/**
 * Étiquette d'axe horizontal qui s'adapte à la place disponible.
 *
 * Avec 20 barres, un nom d'hôte complet ne tient pas sous sa colonne : on le
 * coupe sur deux lignes en privilégiant les séparateurs naturels (point, tiret)
 * et on tronque avec « … » ce qui reste trop long.
 */

const CHAR_WIDTH = 5.4;
const LINE_HEIGHT = 12;

function splitTokens(text) {
  // On garde les séparateurs avec le fragment qui les précède.
  const parts = text.split(/(?<=[.\-_ ])/);
  return parts.length > 1 ? parts : [text];
}

function wrap(text, maxChars, maxLines) {
  const tokens = splitTokens(text);
  const lines = [];
  let current = "";

  for (const token of tokens) {
    if (!current) {
      current = token;
    } else if ((current + token).length <= maxChars) {
      current += token;
    } else {
      lines.push(current);
      current = token;
      if (lines.length === maxLines) break;
    }
  }
  if (lines.length < maxLines && current) lines.push(current);
  else if (current && lines.length === maxLines) {
    lines[maxLines - 1] = `${lines[maxLines - 1]}${current}`;
  }

  // Troncature de la dernière ligne si elle déborde encore.
  const last = lines.length - 1;
  if (lines[last] && lines[last].length > maxChars) {
    lines[last] = `${lines[last].slice(0, Math.max(1, maxChars - 1))}…`;
  }
  return lines;
}

export function WrapTick({ x, y, payload, slot = 60, maxLines = 2 }) {
  const text = String(payload?.value ?? "");
  // On garde une petite marge entre deux étiquettes voisines.
  const maxChars = Math.max(4, Math.floor((slot * 0.9) / CHAR_WIDTH));
  const lines = wrap(text, maxChars, maxLines);

  return (
    <g transform={`translate(${x},${y})`}>
      <text
        x={0}
        y={0}
        dy={10}
        textAnchor="middle"
        fill="#93A4BD"
        fontSize={10}
      >
        {lines.map((line, index) => (
          <tspan key={index} x={0} dy={index === 0 ? 0 : LINE_HEIGHT}>
            {line}
          </tspan>
        ))}
      </text>
    </g>
  );
}

/** Hauteur d'axe nécessaire en fonction du nombre de lignes rendues. */
export function wrapTickHeight(maxLines = 2) {
  return 8 + maxLines * LINE_HEIGHT;
}
