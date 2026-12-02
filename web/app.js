// Shared helpers. Always show AI and user text through esc().
const $ = (id) => document.getElementById(id);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function api(url, options = {}) {
  const opts = { ...options };
  if (opts.json) {
    opts.method = opts.method || "POST";
    opts.headers = { "Content-Type": "application/json" };
    opts.body = JSON.stringify(opts.json);
    delete opts.json;
  }
  const res = await fetch(url, opts);
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && !location.pathname.startsWith("/signin")) location.href = "/signin";
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Please check the form.");
  return data;
}

function showMsg(el, text, isError = false) {
  el.textContent = text;
  el.classList.toggle("error", isError);
}

// "2026-12-01" -> "01/12/2026"
const showDate = (iso) => String(iso).split("-").reverse().join("/");

// The foods of one day as a table. Used on Home and History.
function dayView(day, emptyText) {
  if (!day.items.length) return `<p class="muted">${esc(emptyText)}</p>`;
  const waiting = day.waiting_kcal ? ` <span class="muted">+ ${esc(day.waiting_kcal)} kcal waiting for review</span>` : "";
  const rows = day.items.map((i) => `<tr>
    <td>${esc(i.logged_at.slice(0, 5))}</td>
    <td>${esc(i.food)}${i.status === "pending" ? ' <span class="badge warn">Waiting</span>' : ""}</td>
    <td class="num">${esc(i.grams)}</td><td class="num">${esc(i.count)}</td>
    <td class="num">${esc(i.kcal)}</td><td>${i.kcal_source === "user" ? "You" : "AI guess"}</td></tr>`).join("");
  return `<p style="margin:0 0 8px"><strong>${esc(day.kcal)} kcal</strong>${waiting}</p><div class="table-wrap"><table>
    <thead><tr><th>Time</th><th>Food</th><th class="num">Grams</th><th class="num">Count</th><th class="num">kcal</th><th>kcal from</th></tr></thead>
    <tbody>${rows}</tbody></table></div>`;
}

async function startNav() {
  const here = location.pathname;
  document.querySelectorAll("header a").forEach((a) => {
    if (a.getAttribute("href") === here) a.setAttribute("aria-current", "page");
  });
  $("signout").onclick = async () => {
    await api("/api/signout", { method: "POST" });
    location.href = "/signin";
  };
  const me = await api("/api/me");
  $("who").textContent = me.name;
  return me;
}
