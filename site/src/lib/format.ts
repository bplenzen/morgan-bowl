export function record(w: number, l: number, t = 0): string {
  return t ? `${w}–${l}–${t}` : `${w}–${l}`;
}

/** +1.3 / −0.4 / 0.0, with a real minus sign. */
export function signed(n: number, digits = 1): string {
  const fixed = Math.abs(n).toFixed(digits);
  if (Number(fixed) === 0) return (0).toFixed(digits);
  return `${n > 0 ? '+' : '−'}${fixed}`;
}

export function fixed(n: number | null | undefined, digits = 1): string {
  return n == null ? '–' : n.toFixed(digits);
}

export function pct(n: number | null | undefined, digits = 0): string {
  return n == null ? '–' : `${(n * 100).toFixed(digits)}%`;
}

/** .667 style win percentage. */
export function winPct(n: number): string {
  return n.toFixed(3).replace(/^0/, '');
}

export function ordinal(n: number): string {
  const rem100 = n % 100;
  if (rem100 >= 11 && rem100 <= 13) return `${n}th`;
  return `${n}${{ 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] ?? 'th'}`;
}

export function plural(n: number, word: string): string {
  return `${n} ${word}${n === 1 ? '' : 's'}`;
}
