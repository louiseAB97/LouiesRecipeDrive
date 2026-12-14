import { statSync } from "node:fs";
import { join } from "node:path";
import type { ReceptEntry } from "./teksten";

type Collectie = "recepten" | "recipes";

/** Wijzigingsdatum van het bronbestand = "nieuwste" recept. */
function wijzigingsdatum(recept: ReceptEntry, collectie: Collectie): number {
  try {
    const pad = join(process.cwd(), "src/content", collectie, `${recept.id}.md`);
    return statSync(pad).mtimeMs;
  } catch {
    return 0;
  }
}

function normaliseer(tekst: string): string {
  return tekst.trim().toLowerCase().replace(/\s*\*+$/, "");
}

function gedeeldeTags(a: ReceptEntry, b: ReceptEntry): number {
  const tagsA = new Set(a.data.tags);
  return b.data.tags.filter((t) => tagsA.has(t)).length;
}

function gedeeldeIngredienten(a: ReceptEntry, b: ReceptEntry): number {
  const setA = new Set(a.data.ingredienten.map(normaliseer));
  return b.data.ingredienten.filter((i) => setA.has(normaliseer(i))).length;
}

/**
 * Kies suggestierecepten: eerst de meeste gedeelde tags, dan de meeste
 * gedeelde ingrediënten, dan de nieuwste. Zijn er te weinig matches met
 * een gedeelde tag, vul dan aan met de nieuwste recepten.
 */
export function kiesSuggesties(
  huidig: ReceptEntry,
  alle: ReceptEntry[],
  aantal = 3,
  collectie: Collectie = "recepten",
): ReceptEntry[] {
  const anderen = alle.filter((r) => r.id !== huidig.id);
  const gesorteerd = anderen.sort(
    (x, y) =>
      gedeeldeTags(huidig, y) - gedeeldeTags(huidig, x) ||
      gedeeldeIngredienten(huidig, y) - gedeeldeIngredienten(huidig, x) ||
      wijzigingsdatum(y, collectie) - wijzigingsdatum(x, collectie),
  );
  return gesorteerd.slice(0, aantal);
}
