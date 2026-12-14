import { getImage } from "astro:assets";
import type { GenummerdeFoto } from "./fotos";

/** Een alinea die alleen `[foto 2]` bevat, markeert de plek van foto 2. */
const MARKERING_HTML = /<p>\s*\[foto\s+(\d+)\]\s*<\/p>/gi;
const MARKERING_TEKST = /^\s*\[foto\s+\d+\]\s*$/i;

const BREEDTES = [480, 800] as const;

function escapeAttribuut(tekst: string): string {
  return tekst
    .replace(/&/g, "&amp;")
    .replace(/"/g, "&quot;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

async function figuurHtml(
  foto: GenummerdeFoto,
  titel: string,
  woord = "foto",
): Promise<string> {
  const varianten = await Promise.all(
    BREEDTES.map((breedte) => getImage({ src: foto.meta, width: breedte, format: "webp" })),
  );
  const groot = varianten[varianten.length - 1];
  const srcset = varianten.map((v) => `${v.src} ${v.attributes.width}w`).join(", ");
  const alt = escapeAttribuut(`${titel} – ${woord} ${foto.nummer}`);
  return (
    `<figure class="stap-foto">` +
    `<img src="${groot.src}" srcset="${srcset}" sizes="(min-width: 56rem) 500px, 90vw"` +
    ` width="${groot.attributes.width}" height="${groot.attributes.height}"` +
    ` alt="${alt}" loading="lazy" decoding="async" />` +
    `</figure>`
  );
}

/**
 * Vervangt `[foto N]`-markeringen in de bereiding door de bijbehorende foto.
 * Markeringen zonder bestaande foto verdwijnen stil.
 *
 * Returns de nieuwe HTML en de nummers van de foto's die in de stappen staan.
 */
export async function plaatsStapFotos(
  html: string,
  fotos: GenummerdeFoto[],
  titel: string,
  fotoWoord = "foto",
): Promise<{ html: string; gebruikt: Set<number> }> {
  const perNummer = new Map(fotos.map((f) => [f.nummer, f]));
  const gebruikt = new Set<number>();
  const figuren = new Map<number, string>();

  for (const [, nummer] of html.matchAll(MARKERING_HTML)) {
    const foto = perNummer.get(Number(nummer));
    if (!foto || figuren.has(foto.nummer)) continue;
    figuren.set(foto.nummer, await figuurHtml(foto, titel, fotoWoord));
    gebruikt.add(foto.nummer);
  }

  return {
    html: html.replace(MARKERING_HTML, (_, nummer) => figuren.get(Number(nummer)) ?? ""),
    gebruikt,
  };
}

/** Of een alinea uit de Markdown-bron alleen een fotomarkering is. */
export function isFotoMarkering(alinea: string): boolean {
  return MARKERING_TEKST.test(alinea);
}
