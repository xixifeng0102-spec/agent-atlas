/** Only the first, public summary field can leave the model JSON stream. */
export function partialSummary(json: string): string {
  const prefix = /^\s*\{\s*"summary"\s*:\s*"/.exec(json);
  if (!prefix) return "";
  let raw = "";
  for (let i = prefix[0].length; i < json.length; i++) {
    const char = json[i];
    if (char === '"') break;
    if (char === "\\") {
      const length = json[i + 1] === "u" ? 6 : 2;
      if (i + length > json.length) break;
      raw += json.slice(i, i + length);
      i += length - 1;
    } else raw += char;
  }
  try {
    return (JSON.parse(`"${raw}"`) as string).slice(0, 500);
  } catch {
    return "";
  }
}
