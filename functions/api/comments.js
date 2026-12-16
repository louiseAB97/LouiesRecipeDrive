import { json, readJson, sameOrigin, validPagePath, validSlug, validText } from "../_lib/shared.js";

export async function onRequestGet({ request, env }) {
  if (!env.COMMENTS_DB) return json({ error: "Unavailable" }, 503);
  const slug = new URL(request.url).searchParams.get("slug");
  if (!validSlug(slug)) return json({ error: "Invalid recipe" }, 400);
  try {
    const { results } = await env.COMMENTS_DB.prepare(
      `SELECT id, name, body, created_at, reply FROM comments
       WHERE slug = ? AND status = 'approved' ORDER BY created_at ASC LIMIT 200`,
    ).bind(slug).all();
    return json({
      comments: results,
      sitekey: env.TURNSTILE_SITE_KEY && env.TURNSTILE_SECRET ? env.TURNSTILE_SITE_KEY : null,
    });
  } catch (error) {
    console.error("Could not load comments", error);
    return json({ error: "Unavailable" }, 503);
  }
}

export async function onRequestPost({ request, env }) {
  if (!env.COMMENTS_DB || !env.TURNSTILE_SECRET || !sameOrigin(request)) {
    return json({ error: "Unavailable" }, 403);
  }
  const data = await readJson(request);
  if (!data || !validSlug(data.slug) ||
      !validPagePath(data.page_path, data.slug, data.language) ||
      !validText(data.name, 1, 80) || !validText(data.body, 2, 3000) ||
      !validText(data.token, 1, 2048) || typeof data.notify !== "boolean") {
    return json({ error: "Invalid comment" }, 400);
  }
  const email = typeof data.email === "string" ? data.email.trim() : "";
  if (email && (email.length > 254 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email))) {
    return json({ error: "Invalid email" }, 400);
  }
  if (data.notify && !email) return json({ error: "Email required for notifications" }, 400);
  try {
    const verification = await fetch("https://challenges.cloudflare.com/turnstile/v0/siteverify", {
      method: "POST",
      body: new URLSearchParams({
        secret: env.TURNSTILE_SECRET,
        response: data.token,
      }),
    });
    if (!verification.ok) throw new Error("Turnstile unavailable");
    const result = await verification.json();
    if (!result.success || result.hostname !== new URL(request.url).hostname) {
      return json({ error: "Verification failed" }, 403);
    }
    await env.COMMENTS_DB.prepare(
      `INSERT INTO comments (id, slug, page_path, language, name, email, notify, body)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?)`,
    ).bind(
      crypto.randomUUID(), data.slug, data.page_path, data.language, data.name.trim(),
      data.notify ? email : null, data.notify ? 1 : 0, data.body.trim(),
    ).run();
    return json({ ok: true }, 201);
  } catch (error) {
    console.error("Could not submit comment", error);
    return json({ error: "Unavailable" }, 503);
  }
}
