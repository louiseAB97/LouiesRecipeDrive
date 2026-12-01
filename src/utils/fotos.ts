import type { ImageMetadata } from "astro";

export interface GenummerdeFoto {
  nummer: number;
  meta: ImageMetadata;
}

/**
 * Vindt receptfoto's in src/assets/recepten/ op basis van de slug.
 *
 * Bestandsnamen bepalen de volgorde:
 * - `<slug>.jpg`           -> hoofdfoto (nummer 1)
 * - `<slug>-2.jpg` e.d.    -> extra foto's (oplopend)
 */
const modules = import.meta.glob<{ default: ImageMetadata }>(
  "../assets/recepten/*.{jpg,jpeg,png,webp,avif}",
  { eager: true },
);

/** Alle foto's per slug, gesorteerd en met hun nummer uit de bestandsnaam. */
export function genummerdeFotosPerRecept(): Map<string, GenummerdeFoto[]> {
  const map = new Map<string, GenummerdeFoto[]>();
  for (const [pad, mod] of Object.entries(modules)) {
    const bestand = pad.split("/").pop() ?? "";
    const match = bestand.match(/^(.*?)(?:-(\d+))?\.(jpe?g|png|webp|avif)$/i);
    if (!match) continue;
    const [, slug, nummer] = match;
    const lijst = map.get(slug) ?? [];
    lijst.push({ nummer: nummer ? Number(nummer) : 1, meta: mod.default });
    map.set(slug, lijst);
  }
  for (const lijst of map.values()) lijst.sort((a, b) => a.nummer - b.nummer);
  return map;
}

export function fotosPerRecept(): Map<string, ImageMetadata[]> {
  return new Map(
    [...genummerdeFotosPerRecept()].map(([slug, lijst]) => [slug, lijst.map((f) => f.meta)]),
  );
}
