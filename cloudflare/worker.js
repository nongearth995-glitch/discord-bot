// บอทแจ้งเตือนโพสต์เพจ Facebook เข้า Discord (Cloudflare Workers, รันทุก 1 นาที)
// ต้องมี Secrets: DISCORD_WEBHOOK_URL, FB_PAGE_ID, FB_PAGE_TOKEN
// ต้องมี D1 binding ชื่อ DB
// ไม่บังคับ: DISCORD_MENTION (ค่าเริ่มต้น @everyone)

const API = "https://graph.facebook.com/v26.0";
const MESSAGE = "📢 เพจมีโพสต์ใหม่!";

// ทำแคปชั่นเป็นหัวข้อตัวใหญ่ที่เป็นลิงก์สีฟ้า (ทีละบรรทัด)
function bigLink(text, url) {
  const lines = text.split("\n").map((l) => l.trim()).filter(Boolean);
  let result = "";
  for (const line of lines.length ? lines : ["ดูโพสต์"]) {
    const part = line.includes("://") // Discord ไม่ให้มีลิงก์ซ้อนในข้อความลิงก์
      ? line
      : `## [${line.replaceAll("[", "［").replaceAll("]", "］")}](${url})`;
    if (result.length + part.length + 1 > 4000) break;
    result += part + "\n";
  }
  return result.trim();
}

async function fetchPosts(env) {
  const params = new URLSearchParams({
    fields: "id,message,created_time,permalink_url,full_picture",
    limit: "25",
    access_token: env.FB_PAGE_TOKEN.trim(),
  });
  const r = await fetch(`${API}/${env.FB_PAGE_ID.trim()}/posts?${params}`);
  const data = await r.json();
  if (!r.ok) {
    throw new Error(`Facebook ตอบ ${r.status} (code ${data.error?.code}): ${data.error?.message}`);
  }
  return data.data ?? [];
}

async function send(env, post) {
  const embed = {
    description: bigLink((post.message ?? "").slice(0, 2000), post.permalink_url),
    timestamp: post.created_time,
  };
  if (post.full_picture) embed.image = { url: post.full_picture };
  const mention = (env.DISCORD_MENTION ?? "").trim() || "@everyone";
  const r = await fetch(env.DISCORD_WEBHOOK_URL.trim(), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      content: `${mention} ${MESSAGE}`,
      embeds: [embed],
      allowed_mentions: { parse: ["everyone", "roles", "users"] },
    }),
  });
  if (!r.ok) throw new Error(`Discord ตอบ ${r.status}`); // รอบถัดไปจะลองใหม่
}

async function run(env) {
  const missing = ["DISCORD_WEBHOOK_URL", "FB_PAGE_ID", "FB_PAGE_TOKEN", "DB"].filter((n) => !env[n]);
  if (missing.length) throw new Error("ยังไม่ได้ตั้งค่า: " + missing.join(", "));

  await env.DB.prepare("CREATE TABLE IF NOT EXISTS seen (id TEXT PRIMARY KEY)").run();
  const { n } = await env.DB.prepare("SELECT COUNT(*) AS n FROM seen").first();
  const posts = await fetchPosts(env);
  if (!posts.length) throw new Error("ไม่พบโพสต์: ตรวจ FB_PAGE_ID และสิทธิ์ของ token");

  const claim = (id) => env.DB.prepare("INSERT OR IGNORE INTO seen (id) VALUES (?)").bind(id);

  if (n === 0) { // รอบแรกแค่จดไว้ ไม่ส่งโพสต์เก่า
    await env.DB.batch(posts.map((p) => claim(p.id)));
    console.log(`รอบแรก: จดโพสต์ไว้ ${posts.length} รายการ`);
    return;
  }

  for (const post of [...posts].reverse()) {
    // จองก่อนส่ง กันส่งซ้ำเมื่อสองรอบทำงานซ้อนกัน
    const { meta } = await claim(post.id).run();
    if (!meta.changes) continue;
    try {
      await send(env, post);
      console.log("ส่งแล้ว " + post.id);
    } catch (e) {
      await env.DB.prepare("DELETE FROM seen WHERE id = ?").bind(post.id).run();
      throw e;
    }
  }
}

export default {
  async scheduled(event, env, ctx) {
    await run(env);
  },
};
