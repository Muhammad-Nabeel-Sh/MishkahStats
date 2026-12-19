// Searching analyses by name: hyphens, dashes and spaces count as the same, so "t test" finds
// "t-test" and "multiple-response" finds "Multiple Response".

function fold(text: string): string {
  return text.toLowerCase().replace(/[-\u2010-\u2015\u2212\s]+/g, " ");
}

/** True when the name contains the query (spaces around the query are ignored). */
export function nameMatches(name: string, query: string): boolean {
  return fold(name).includes(fold(query.trim()));
}
