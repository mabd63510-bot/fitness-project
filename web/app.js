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
