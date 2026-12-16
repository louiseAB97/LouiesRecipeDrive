export function json(data, status = 200) {
  return Response.json(data, {
    status,
    headers: { "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" },
  });
}

export async function readJson(request) {
  if (!request.headers.get("content-type")?.toLowerCase().startsWith("application/json")) {
    return null;
  }
  const text = await request.text();
  if (text.length > 12000) return null;
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}

export function sameOrigin(request) {
  const origin = request.headers.get("origin");
  return origin === new URL(request.url).origin;
}

export function validText(value, min, max) {
  return typeof value === "string" && value.trim().length >= min &&
    value.trim().length <= max && !/[\u0000-\u0008\u000b\u000e-\u001f]/u.test(value);
}

export function validSlug(slug) {
  return typeof slug === "string" && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(slug) &&
    slug.length <= 120;
}

export function validPagePath(path, slug, language) {
  if (typeof path !== "string" || !validSlug(slug)) return false;
  if (language === "nl") return path === `/recepten/${slug}` ||
    path === `/recepten/${slug}/`;
  return language === "en" && /^\/en\/recipes\/[a-z0-9]+(?:-[a-z0-9]+)*\/?$/.test(path) &&
    path.length <= 150;
}
