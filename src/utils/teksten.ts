import type { CollectionEntry } from "astro:content";

/** UI-taal van de site: "nl" is de hoofdtaal, "en" leeft onder /en/. */
export type Taal = "nl" | "en";

/**
 * Structureel type voor recepten uit beide collecties (recepten en recipes
 * delen hetzelfde schema), zodat componenten taalonafhankelijk zijn.
 */
export type ReceptEntry = Pick<
  CollectionEntry<"recepten">,
  "id" | "body" | "data"
>;

/** Vaste routes per taal (NL zonder prefix, EN onder /en). */
const routes = {
  home: { nl: "/", en: "/en/" },
  recepten: { nl: "/recepten", en: "/en/recipes" },
  tags: { nl: "/tags", en: "/en/tags" },
  zoeken: { nl: "/zoeken", en: "/en/search" },
  over: { nl: "/over", en: "/en/about" },
  privacy: { nl: "/privacy", en: "/en/privacy" },
} as const;

export function route(taal: Taal, naam: keyof typeof routes): string {
  return routes[naam][taal];
}

export function receptPad(taal: Taal, id: string): string {
  return `${route(taal, "recepten")}/${id}`;
}

export function tagPad(taal: Taal, tag: string): string {
  return taal === "en" ? `/en/tag/${tag}` : `/tag/${tag}`;
}

/** Tags blijven in beide talen dezelfde URL-sleutel; alleen de zichtbare naam verandert. */
const engelseTagNamen: Record<string, string> = {
  aziatisch: "Asian",
  bbq: "BBQ",
  chinees: "Chinese",
  chocola: "Chocolate",
  dessert: "Dessert",
  eenpansgerechten: "One-pot",
  eenpersoons: "For one",
  gnocchi: "Gnocchi",
  italiaans: "Italian",
  japans: "Japanese",
  kip: "Chicken",
  koreaans: "Korean",
  noedels: "Rice noodles",
  noodles: "Noodles",
  pasta: "Pasta",
  peulvruchten: "Legumes",
  soep: "Soup",
  tofu: "Tofu",
  vegan: "Vegan",
  zoet: "Sweet",
};

export function tagNaam(taal: Taal, tag: string): string {
  const naam = taal === "en" ? (engelseTagNamen[tag] ?? tag) : tag;
  if (naam === "bbq") return "BBQ";
  return naam.charAt(0).toLocaleUpperCase(taal === "en" ? "en" : "nl") + naam.slice(1);
}

/** Woord voor "foto" in alt-teksten en aria-labels. */
export function fotoWoord(taal: Taal): string {
  return taal === "en" ? "photo" : "foto";
}

/** Aanduiding voor het aantal personen, per taal. */
export function personenTekst(taal: Taal, personen: number): string {
  if (taal === "en") return `${personen} ${personen === 1 ? "person" : "persons"}`;
  return `${personen} ${personen === 1 ? "persoon" : "personen"}`;
}
