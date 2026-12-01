export function normalizeText(value: string | null | undefined): string {
  return String(value || "")
    .replace(/\s+/g, " ")
    .trim();
}

export function textMatches(
  actual: string | null | undefined,
  expected: string,
  exact = false
): boolean {
  const a = normalizeText(actual).toLowerCase();
  const b = normalizeText(expected).toLowerCase();

  return exact ? a === b : a.includes(b);
}
