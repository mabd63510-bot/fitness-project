let pending = [];
let previewUrls = [];

async function loadMe() {
  const me = await startNav();
  $("hello").textContent = me.name;
  $("stats").textContent = `Age ${me.age} · Start ${me.start_weight} kg · Now ${me.current_weight} kg`;
  $("weight").value = me.current_weight;
  $("review-box").hidden = !me.require_approval;
}

function itemsTable(entry) {
  if (!entry.items.length) {
    return `<p class="muted">${entry.has_ai ? "Bot1 found no food here." : "Bot1 has not read this entry yet."}</p>`;
  }
  const rows = entry.items.map((i) => `<tr>
    <td>${esc(i.food)}</td><td class="num">${esc(i.grams)}</td><td class="num">${esc(i.count)}</td>
    <td class="num">${esc(i.kcal)}</td><td>${i.route === "product" ? "Product" : "Food"}</td></tr>`).join("");
  const total = entry.items.reduce((sum, i) => sum + i.kcal, 0);
  return `<div class="table-wrap"><table>
    <thead><tr><th>Food</th><th class="num">Grams</th><th class="num">Count</th><th class="num">kcal (AI guess)</th><th>Type</th></tr></thead>
    <tbody>${rows}</tbody>
    <tfoot><tr><th colspan="3">Total</th><th class="num">${total}</th><th></th></tr></tfoot>
  </table></div>`;
}

function editRow(i = { food: "", grams: 0, count: 1, kcal: 0, route: "daily_food" }) {
  return `<tr data-id="${esc(i.id ?? "")}">
    <td><input aria-label="Food" data-f="food" value="${esc(i.food)}" maxlength="200" required></td>
    <td><input aria-label="Grams" data-f="grams" type="number" min="0" step="0.1" value="${esc(i.grams)}"></td>
    <td><input aria-label="Count" data-f="count" type="number" min="0" step="1" value="${esc(i.count)}"></td>
    <td><input aria-label="Calories" data-f="kcal" type="number" min="0" step="1" value="${esc(i.kcal)}"></td>
    <td><select aria-label="Type" data-f="route">
      <option value="daily_food" ${i.route === "daily_food" ? "selected" : ""}>Food</option>
      <option value="product" ${i.route === "product" ? "selected" : ""}>Product</option>
    </select></td>
    <td><button class="link" type="button" data-remove>Remove</button></td></tr>`;
}

function renderReview() {
  $("review-count").textContent = pending.length ? `(${pending.length} waiting)` : "";
  if (!pending.length) {
    $("review").innerHTML = '<p class="muted">Nothing to review.</p>';
    return;
  }
  $("review").innerHTML = pending.map((e) => {
    const photos = Array.from({ length: e.image_count }, (_, n) =>
      `<img src="/api/entries/${e.id}/images/${n}" alt="Photo ${n + 1} of this entry" loading="lazy">`).join("");
    const canEdit = e.has_ai;
    return `<article class="entry" data-entry="${e.id}">
      <div class="muted">${esc(e.created_at)} · pending</div>
      ${photos ? `<div class="thumbs">${photos}</div>` : ""}
      ${e.text ? `<p>${esc(e.text)}</p>` : ""}
      <div data-body>${itemsTable(e)}</div>
      <div class="row" style="margin-top:10px" data-actions>
        ${canEdit ? `<button class="btn" data-act="approve">Approve</button>
        <button class="btn ghost" data-act="edit">Edit</button>` : `<button class="btn" data-act="retry">Retry Bot1</button>`}
        <button class="btn danger" data-act="reject">Reject</button>
      </div>
      <p class="msg" data-msg role="status"></p>
    </article>`;
  }).join("");
}

async function loadToday() {
  try {
    $("today").innerHTML = dayView(await api("/api/day"), "You have not added any food today.");
  } catch (err) {
    $("today").innerHTML = `<p class="msg error">${esc(err.message)}</p>`;
  }
}

async function loadReview() {
  pending = await api("/api/entries");
  renderReview();
  await loadToday();
}

function startEdit(card, entry) {
  card.querySelector("[data-body]").innerHTML = `<div class="table-wrap"><table>
    <thead><tr><th>Food</th><th>Grams</th><th>Count</th><th>kcal</th><th>Type</th><th></th></tr></thead>
    <tbody>${entry.items.map(editRow).join("")}</tbody></table></div>
    <button class="link" type="button" data-add style="margin-top:8px">+ Add item</button>`;
  card.querySelector("[data-actions]").innerHTML = `<button class="btn" data-act="save">Save</button>
    <button class="btn ghost" data-act="cancel">Cancel</button>`;
}

function readEdits(card) {
  return [...card.querySelectorAll("tbody tr")].map((row) => {
    const get = (f) => row.querySelector(`[data-f="${f}"]`).value;
    return {
      id: row.dataset.id ? Number(row.dataset.id) : null,
      food: get("food").trim(), grams: Number(get("grams")), count: Math.trunc(Number(get("count"))),
      kcal: Math.trunc(Number(get("kcal"))), route: get("route"),
    };
  });
}

$("review").addEventListener("click", async (e) => {
  const card = e.target.closest("[data-entry]");
  if (!card) return;
  const entry = pending.find((p) => p.id === Number(card.dataset.entry));
  if (e.target.matches("[data-remove]")) return e.target.closest("tr").remove();
  if (e.target.matches("[data-add]")) return card.querySelector("tbody").insertAdjacentHTML("beforeend", editRow());
  const act = e.target.dataset.act;
  if (!act) return;
  if (act === "edit") return startEdit(card, entry);
  if (act === "cancel") return renderReview();

  const msg = card.querySelector("[data-msg]");
  card.querySelectorAll("button").forEach((b) => (b.disabled = true));
  try {
    if (act === "save") {
      const items = readEdits(card);
      if (items.some((i) => !i.food)) throw new Error("Every item needs a food name.");
      await api(`/api/entries/${entry.id}/edit`, { json: { items } });
    } else {
      showMsg(msg, act === "retry" ? "Bot1 is working..." : "Saving...");
      const result = await api(`/api/entries/${entry.id}/${act}`, { method: "POST" });
      if (result.ai_error) throw new Error(result.ai_error);
    }
    await loadReview();
  } catch (err) {
    showMsg(msg, err.message, true);
    card.querySelectorAll("button").forEach((b) => (b.disabled = false));
  }
});

$("photos").onchange = () => {
  previewUrls.forEach(URL.revokeObjectURL);
  previewUrls = [...$("photos").files].map((f) => URL.createObjectURL(f));
  $("previews").replaceChildren(...previewUrls.map((url, n) => {
    const img = new Image();
    img.src = url;
    img.alt = `Selected photo ${n + 1}`;
    return img;
  }));
};

$("entry-form").onsubmit = async (e) => {
  e.preventDefault();
  const body = new FormData();
  body.append("text", $("text").value);
  [...$("photos").files].forEach((f) => body.append("files", f));
  $("send").disabled = true;
  showMsg($("entry-msg"), "Saved. Bot1 is reading your food...");
  try {
    const result = await api("/api/entries", { method: "POST", body });
    if (result.ai_error) showMsg($("entry-msg"), `Entry saved, but Bot1 failed: ${result.ai_error}`, true);
    else showMsg($("entry-msg"), `Done. Bot1 found ${result.items} item(s).`);
    $("entry-form").reset();
    $("photos").onchange();
    await loadReview();
  } catch (err) {
    showMsg($("entry-msg"), err.message, true);
  }
  $("send").disabled = false;
};

$("weight-form").onsubmit = async (e) => {
  e.preventDefault();
  try {
    await api("/api/weight", { json: { weight: Number($("weight").value) } });
    showMsg($("weight-msg"), "Weight saved.");
    await loadMe();
  } catch (err) {
    showMsg($("weight-msg"), err.message, true);
  }
};

loadMe().then(loadReview).catch((err) => showMsg($("entry-msg"), err.message, true));
