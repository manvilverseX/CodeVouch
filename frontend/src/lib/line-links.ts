/**
 * The backend does not return a COBOL-to-Java line map, so none is claimed here.
 * A link means only this: both lines use the same names or the same quoted text
 * (`LS-RESULT-CODE` and `lsResultCode`, `'VACT'` and `"VACT"`).
 */
export interface CodeLine {
  n: number;
  text: string;
  kind: 'comment' | 'code' | 'blank';
}

export interface LineLink {
  cobol: number;
  java: number;
}

export function toLines(source: string, language: 'cobol' | 'java'): CodeLine[] {
  const comment = language === 'cobol' ? /^.{6}\*/ : /^\s*(\/\/|\/?\*)/;
  return source.split(/\r?\n/).map((text, i) => ({
    n: i + 1,
    text,
    kind: text.trim() === '' ? 'blank' : comment.test(text) ? 'comment' : 'code',
  }));
}

const squash = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, '');

function tokens(line: CodeLine, language: 'cobol' | 'java'): Set<string> {
  const out = new Set<string>();
  if (line.kind !== 'code') return out;
  const quoted = language === 'cobol' ? /'([^']*)'|"([^"]*)"/g : /"([^"]*)"/g;
  const rest = line.text.replace(quoted, (_m, first?: string, second?: string | number) => {
    const key = squash(first ?? (typeof second === 'string' ? second : ''));
    if (key) out.add(`"${key}`);
    return ' ';
  });
  if (language === 'cobol') {
    // Only hyphenated names: bare words are mostly COBOL verbs. "1000-VALIDATE-DATE" -> "validatedate"
    for (const name of rest.match(/[A-Z0-9]+(?:-[A-Z0-9]+)+/gi) ?? []) {
      const key = squash(name.replace(/^\d+-/, ''));
      if (key.length > 4) out.add(key);
    }
  } else {
    for (const name of rest.match(/[A-Za-z_][A-Za-z0-9_]*/g) ?? []) {
      const key = squash(name);
      if (key.length > 4) out.add(key);
    }
  }
  // A line that sets a name matches a line that sets the same name before one that only reads it.
  const set = language === 'cobol' ? /\b(?:TO|COMPUTE)\s+([A-Z0-9-]+)/i.exec(rest) : /([A-Za-z_][A-Za-z0-9_]*)\s*=(?!=)/.exec(rest);
  if (set && squash(set[1]).length > 4) out.add(`=${squash(set[1])}`);
  return out;
}

/**
 * Picks the stretch of Java that shares the most with the COBOL lines on show, then links
 * lines inside it in order. Rare names count for more than common ones.
 */
export function linkLines(
  cobol: CodeLine[],
  java: CodeLine[],
  windowSize: number,
): { javaStart: number; links: LineLink[] } {
  const cobolTokens = cobol.map((l) => tokens(l, 'cobol'));
  const javaTokens = java.map((l) => tokens(l, 'java'));
  const seen = new Map<string, number>();
  javaTokens.forEach((set) => set.forEach((t) => seen.set(t, (seen.get(t) ?? 0) + 1)));

  const score = (a: Set<string>, b: Set<string>) => {
    let total = 0;
    a.forEach((t) => {
      if (b.has(t)) total += (t.startsWith('=') ? 3 : t.startsWith('"') ? 2 : 1) / Math.sqrt(seen.get(t) ?? 1);
    });
    return total;
  };
  const table = cobolTokens.map((c) => javaTokens.map((j) => score(c, j)));

  let javaStart = 0;
  let best = 0;
  for (let s = 0; s <= Math.max(0, java.length - windowSize); s += 1) {
    const end = Math.min(java.length, s + windowSize);
    let total = 0;
    for (const row of table) {
      let top = 0;
      for (let j = s; j < end; j += 1) if (row[j] > top) top = row[j];
      total += top;
    }
    if (total > best + 1e-9) {
      best = total;
      javaStart = s;
    }
  }
  if (best === 0) return { javaStart: 0, links: [] };

  // Order-preserving best match between the two windows.
  const width = Math.min(windowSize, java.length - javaStart);
  const at = (i: number, j: number) => table[i][javaStart + j];
  const dp = Array.from({ length: cobol.length + 1 }, () => new Float64Array(width + 1));
  for (let i = cobol.length - 1; i >= 0; i -= 1) {
    for (let j = width - 1; j >= 0; j -= 1) {
      const take = at(i, j) > 0 ? at(i, j) + dp[i + 1][j + 1] : 0;
      dp[i][j] = Math.max(dp[i + 1][j], dp[i][j + 1], take);
    }
  }
  const links: LineLink[] = [];
  let i = 0;
  let j = 0;
  while (i < cobol.length && j < width) {
    if (at(i, j) > 0 && Math.abs(dp[i][j] - (at(i, j) + dp[i + 1][j + 1])) < 1e-9) {
      links.push({ cobol: cobol[i].n, java: java[javaStart + j].n });
      i += 1;
      j += 1;
    } else if (dp[i + 1][j] >= dp[i][j + 1]) i += 1;
    else j += 1;
  }
  return { javaStart, links };
}
