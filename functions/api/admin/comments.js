import { json, readJson, validText } from "../../_lib/shared.js";

async function authorized(request, secret) {
  const token = request.headers.get("authorization")?.replace(/^Bearer /, "");
  if (!secret || !token || token.length !== secret.length) return false;
  const [given, expected] = await Promise.all(
    [token, secret].map((value) => crypto.subtle.digest("SHA-256", new TextEncoder().encode(value))),
  );
  return new Uint8Array(given).every((byte, index) => byte === new Uint8Array(expected)[index]);
}

export async function onRequestGet({ request, env }) {
  if (!await authorized(request, env.COMMENTS_ADMIN_KEY)) {
    return json({ error: "Unauthorized" }, 401);
  }
  if (!env.COMMENTS_DB) return json({ error: "Unavailable" }, 503);
  try {
    await expireEmailAddresses(env.COMMENTS_DB);
    const { results } = await env.COMMENTS_DB.prepare(
      `SELECT id, slug, name, body, email, notify, language, page_path, status, reply,
              notified_at, created_at
       FROM comments ORDER BY CASE WHEN status = 'pending' THEN 0 ELSE 1 END,
                              created_at DESC LIMIT 200`,
    ).all();
    return json({ comments: results });
  } catch (error) {
    console.error("Could not load moderation queue", error);
    return json({ error: "Unavailable" }, 503);
  }
}

async function expireEmailAddresses(database) {
  await database.prepare(
    `UPDATE comments SET email = NULL, notify = 0
     WHERE email IS NOT NULL AND datetime(created_at) < datetime('now', '-6 months')`,
  ).run();
}

async function notifyAuthor(comment, env) {
  if (!comment.notify || !comment.email || comment.notified_at) return true;
  if (!env.RESEND_API_KEY || !env.COMMENTS_FROM_EMAIL) return false;
  const url = new URL(`${comment.page_path}#reactie-${comment.id}`, "https://louiesrecipedrive.com");
  const en = comment.language === "en";
  const response = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: {
      "Authorization": `Bearer ${env.RESEND_API_KEY}`,
      "Content-Type": "application/json",
      "Idempotency-Key": `comment-reply-${comment.id}`,
    },
    body: JSON.stringify({
      from: env.COMMENTS_FROM_EMAIL,
      to: [comment.email],
      subject: en ? "Louie replied to your comment" : "Louie heeft op je reactie geantwoord",
      text: en
        ? `Louie replied to your comment on Louie's Recipe Drive.\n\nRead it here: ${url}`
        : `Louie heeft op je reactie op Louie's Recipe Drive geantwoord.\n\nLees het antwoord hier: ${url}`,
    }),
  });
  if (!response.ok) {
    console.error("Resend failed", response.status);
    return false;
  }
  await env.COMMENTS_DB.prepare(
    `UPDATE comments SET notified_at = CURRENT_TIMESTAMP, email = NULL, notify = 0
     WHERE id = ? AND notified_at IS NULL`,
  ).bind(comment.id).run();
  return true;
}

export async function onRequestPost({ request, env }) {
  if (!await authorized(request, env.COMMENTS_ADMIN_KEY)) {
    return json({ error: "Unauthorized" }, 401);
  }
  if (!env.COMMENTS_DB || request.headers.get("origin") !== new URL(request.url).origin) {
    return json({ error: "Unavailable" }, 403);
  }
  const data = await readJson(request);
  if (!data || typeof data.id !== "string" || !/^[0-9a-f-]{36}$/.test(data.id) ||
      !["approve", "reject", "delete", "reply", "notify"].includes(data.action)) {
    return json({ error: "Invalid action" }, 400);
  }
  try {
    await expireEmailAddresses(env.COMMENTS_DB);
    const comment = await env.COMMENTS_DB.prepare(
      "SELECT * FROM comments WHERE id = ?",
    ).bind(data.id).first();
    if (!comment) return json({ error: "Not found" }, 404);
    if (data.action === "approve" && comment.status === "pending") {
      await env.COMMENTS_DB.prepare(
        "UPDATE comments SET status = 'approved' WHERE id = ? AND status = 'pending'",
      ).bind(data.id).run();
    } else if (data.action === "reject" && comment.status === "pending") {
      await env.COMMENTS_DB.prepare(
        "DELETE FROM comments WHERE id = ? AND status = 'pending'",
      ).bind(data.id).run();
    } else if (data.action === "delete") {
      await env.COMMENTS_DB.prepare("DELETE FROM comments WHERE id = ?").bind(data.id).run();
    } else if (data.action === "reply" && comment.status === "approved" &&
               comment.reply === null && validText(data.reply, 1, 3000)) {
      await env.COMMENTS_DB.prepare(
        "UPDATE comments SET reply = ?, replied_at = CURRENT_TIMESTAMP WHERE id = ? AND reply IS NULL",
      ).bind(data.reply.trim(), data.id).run();
    } else if (data.action !== "notify") {
      return json({ error: "Invalid state" }, 409);
    }
    if (data.action === "reply" || data.action === "notify") {
      const updated = await env.COMMENTS_DB.prepare(
        "SELECT * FROM comments WHERE id = ?",
      ).bind(data.id).first();
      if (updated.status !== "approved" || !updated.reply) {
        return json({ error: "Invalid state" }, 409);
      }
      const sent = await notifyAuthor(updated, env);
      return json({ ok: true, notified: sent, retry: !sent });
    }
    return json({ ok: true });
  } catch (error) {
    console.error("Could not moderate comment", error);
    return json({ error: "Unavailable" }, 503);
  }
}
