(() => {
  "use strict";

  const tg = window.Telegram && window.Telegram.WebApp;
  if (tg) {
    tg.ready();
    tg.expand();
  }
  const initData = tg ? tg.initData : "";
  const $ = (id) => document.getElementById(id);
  const view = $("view");
  const tabs = $("tabs");
  const sheet = $("sheet");
  const backdrop = $("backdrop");
  const toastEl = $("toast");
  const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ------------------------------------------------------------ small helpers
  const MODES = ["off", "draft", "auto"];
  const MODE_LABELS = { off: "O'chiq", draft: "Tasdiqlab", auto: "Avtomatik" };
  const MODE_HINTS = {
    off: "Bot mijozlarga javob tayyorlamaydi.",
    draft: "Bot javob tayyorlaydi, siz tasdiqlaganingizdan keyin yuboriladi.",
    auto: "Bot ishonchi komil bo'lgan javoblarni o'zi yuboradi.",
  };
  const GROUP_MODE_LABELS = { mention: "Faqat tilga olinganda", all: "Har bir xabarga", off: "O'chirilgan" };
  const REPLY_LABELS = { "": "Doim", inside: "Faqat ish vaqtida", outside: "Faqat ish vaqtidan tashqarida" };
  const WEEKDAYS = ["Ya", "Du", "Se", "Ch", "Pa", "Ju", "Sh"];
  const TEMPLATE_KEYS = [["1", "Kurs"], ["2", "Go'zallik salon"], ["3", "Do'kon"], ["4", "Klinika"]];
  const SNIPPETS = { Narxlar: "Narxlar:\n- ", Manzil: "Manzil: ", "Ish vaqti": "Ish vaqti: ", "Yetkazib berish": "Yetkazib berish: ", Aloqa: "Aloqa: " };
  const TOPICS = { Narxlar: /narx|so'm|\$/i, Manzil: /manzil|ko'cha/i, "Ish vaqti": /ish vaqt|\d{1,2}:\d{2}/i, "Yetkazib berish": /yetkaz|dostavka/i, Aloqa: /aloqa|telefon|\+998/i };

  const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
  ));
  const icon = (path) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/></svg>`;
  const ICONS = {
    next: "M9 5l7 7-7 7", check: "M5 12.500l4.500 4.500L19 7", chat: "M4 5h16v11H10l-5 4v-4H4z",
    stats: "M5 20v-7M12 20V4M19 20v-11", clock: "M12 3a9 9 0 100 18 9 9 0 000-18zM12 7v5l3 2",
    groups: "M9 11a3 3 0 100-6 3 3 0 000 6zM3 20c0-7 12-7 12 0M16 6a3 3 0 010 5M18 15c2 1 3 2 3 5",
    post: "M4 12l16-8-6 16-3-6z", star: "M12 3l2.700 5.600 6.100.9-4.400 4.300 1 6.100-5.400-2.900-5.400 2.900 1-6.100-4.400-4.300 6.100-.9z",
  };
  const empty = (title, text, button = "") => `<div class="empty">${icon(ICONS.chat)}<h2>${esc(title)}</h2><p>${esc(text)}</p>${button}</div>`;
  const options = (labels, selected) => Object.entries(labels).map(
    ([value, label]) => `<option value="${esc(value)}" ${value === selected ? "selected" : ""}>${esc(label)}</option>`
  ).join("");
  const goButton = (to, label, cls = "primary") => `<button class="btn ${cls}" type="button" data-act="go" data-go="${to}">${esc(label)}</button>`;
  const initial = (name) => esc([...String(name || "?").trim()][0] || "?").toUpperCase();

  const haptic = (type) => {
    const h = tg && tg.HapticFeedback;
    if (!h) return;
    try {
      if (type === "tap") h.selectionChanged();
      else h.notificationOccurred(type);
    } catch (_) { /* eski Telegram versiyalari */ }
  };

  function toast(message, ok = true) {
    toastEl.textContent = message;
    toastEl.className = "toast show" + (ok ? "" : " bad");
    haptic(ok ? "success" : "error");
    if (ok) window.NewYear?.burst(innerWidth / 2, innerHeight - 130, 24);
    clearTimeout(toast.timer);
    toast.timer = setTimeout(() => { toastEl.className = "toast"; }, ok ? 2200 : 4000);
  }

  // Har so'rov 15 soniyada tugaydi: server osilib qolsa ekran cheksiz yuklanmaydi
  const API_TIMEOUT_MS = 15000;

  async function api(method, path, body) {
    let res;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), path === "/account/try" ? 90000 : API_TIMEOUT_MS);
    try {
      res = await fetch("/api" + path, {
        method,
        headers: { "Content-Type": "application/json", Authorization: "tma " + initData },
        body: body === undefined ? undefined : JSON.stringify(body),
        signal: controller.signal,
      });
    } catch (err) {
      if (err && err.name === "AbortError") throw new Error("Server javob bermadi. Birozdan keyin qayta urinib ko'ring.");
      throw new Error("Internet aloqasi yo'q. Ulanishni tekshirib, qayta urinib ko'ring.");
    } finally {
      clearTimeout(timer);
    }
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || "Xatolik yuz berdi");
    return data;
  }

  // Saqlanmagan matnlar: ekran yangilansa yoki almashsa ham yo'qolmaydi
  const unsaved = new Map();
  const keyOf = (t) => `${t.form.dataset.form}:${t.form.dataset.id || ""}:${t.name}`;
  const forget = (prefix) => { for (const key of unsaved.keys()) if (key.startsWith(prefix)) unsaved.delete(key); };

  function restore(root) {
    root.querySelectorAll("form textarea, form select, form input:not([type=checkbox])").forEach((t) => {
      if (unsaved.has(keyOf(t))) t.value = unsaved.get(keyOf(t));
    });
    root.querySelectorAll("textarea").forEach(grow);
  }

  function grow(t) {
    t.style.height = "auto";
    t.style.height = Math.min(t.scrollHeight + 2, 320) + "px";
  }

  let inboxIds = null; // oxirgi ko'rilgan xabarlar, yangisi kelganini bilish uchun
  const badge = (count) => { tabs.querySelector('[data-tab="inbox"]').dataset.badge = count || ""; };

  // ------------------------------------------------------------ home
  function headline(home) {
    if (home.pending) return [`${home.pending} ta xabar javobingizni kutyapti`, "Shu yerning o'zida javob bering, Telegram chatlarini qidirish shart emas."];
    if (!home.setup.connected) return ["Botni biznes hisobingizga ulang", "Ulanmaguncha mijozlar xabari botga kelmaydi."];
    if (!home.setup.kb) return ["Botga biznesingizni tanishtiring", "Narx, manzil va ish vaqtini yozsangiz, bot javob bera boshlaydi."];
    if (home.paused_until) return ["Bot pauzada", `${clockOf(home.paused_until)} gacha mijozlarga javob tayyorlanmaydi.`];
    return ["Hammasiga javob berilgan", home.today ? `Bugun ${home.today} ta javob yuborildi.` : "Yangi xabar kelsa, shu yerda ko'rinadi."];
  }

  const clockOf = (seconds) => new Date(seconds * 1000).toLocaleTimeString("uz-UZ", { hour: "2-digit", minute: "2-digit" });

  const weekday = (day) => WEEKDAYS[new Date(day + "T12:00:00").getDay()];

  /** A smooth area line for the last seven days; the numbers sit under it, in the same columns. */
  function trend(days) {
    const max = Math.max(1, ...days.map((d) => d.count));
    const pts = days.map((d, i) => [i * 100 + 50, 92 - (d.count / max) * 80]);
    const line = pts.reduce((path, [x, y], i) => {
      if (!i) return `M${x} ${y}`;
      const [px, py] = pts[i - 1];
      return `${path}C${px + 50} ${py} ${x - 50} ${y} ${x} ${y}`;
    }, "");
    return `<svg class="spark" viewBox="0 0 ${days.length * 100} 100" preserveAspectRatio="none" role="img" aria-label="So'nggi 7 kundagi javoblar: ${days.map((d) => d.count).join(", ")}">
        <defs><linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--brand)" stop-opacity=".38"/><stop offset="1" stop-color="var(--brand)" stop-opacity="0"/></linearGradient></defs>
        <path class="area" d="${line}L${pts[pts.length - 1][0]} 100L${pts[0][0]} 100Z"/><path class="line" d="${line}"/>
      </svg>
      <div class="axis">${days.map((d) => `<span><b>${d.count}</b>${weekday(d.day)}</span>`).join("")}</div>`;
  }

  /** Share of the week's questions that got an answer. */
  function ring(days) {
    const answered = days.reduce((sum, d) => sum + d.count, 0);
    const all = answered + days.reduce((sum, d) => sum + (d.missed || 0), 0);
    const percent = all ? Math.round((answered / all) * 100) : null;
    return `<div class="ring"><svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="44"/>${percent ? `<circle class="arc" cx="50" cy="50" r="44" pathLength="100" stroke-dasharray="${percent} 100"/>` : ""}</svg>
      <strong>${percent === null ? "—" : percent + "%"}</strong></div>`;
  }

  function status(home) {
    const [label, idle] = !home.setup.connected ? ["Ulanmagan", true] : home.paused_until ? ["Pauzada", true]
      : home.mode === "off" ? ["O'chiq", true] : [`Ishlayapti · ${MODE_LABELS[home.mode]}`, false];
    return `<span class="status ${idle ? "idle" : ""}"><i></i>${label}</span>`;
  }

  const STEPS = [
    ["connected", "Telegram Business'ga ulash", "help"],
    ["kb", "Bilim bazasini to'ldirish", "kb"],
    ["mode", "Javob rejimini yoqish", "mode"],
    ["hours", "Ish vaqtini belgilash", "schedule"],
  ];

  async function renderHome() {
    const home = await api("GET", "/home");
    badge(home.pending);
    const [title, text] = headline(home);
    const done = STEPS.filter(([key]) => home.setup[key]).length;
    const action = home.pending ? goButton("inbox", "Javob berish")
      : !home.setup.kb ? goButton("kb", "Bilim bazasini to'ldirish") : "";
    const next = home.next_milestone;
    return `
      <section class="hero">
        ${status(home)}
        <h2>${esc(title)}</h2>
        <p>${esc(text)}</p>
        ${action}
      </section>
      ${window.NewYear?.banner() || ""}
      <div class="duo">
        <div class="kpi"><small>Javob ulushi, 7 kun</small>${ring(home.days)}</div>
        <div class="kpi"><small>Bugungi javoblar</small><b data-count="${home.today}">${home.today}</b>
          <small>Kutayotganlar</small><b data-count="${home.pending}">${home.pending}</b></div>
      </div>
      <section class="card">
        <div class="row" style="margin-top:0"><h2>Haftalik faollik</h2><button class="pill" type="button" data-act="go" data-go="stats">Batafsil</button></div>
        ${trend(home.days)}
      </section>
      ${home.waiting && home.waiting.length ? `
      <h2 class="section-title">Navbatda</h2>
      <div class="list">${home.waiting.map((w) => `
        <button class="item" type="button" data-act="go" data-go="inbox">
          <span class="avatar">${initial(w.who)}</span>
          <span class="item-main"><span class="who">${esc(w.who || "Mijoz")}</span><small>${esc(w.text)}</small></span>
          <span class="chip ${w.kind === "question" ? "warn" : "got"}">${w.kind === "question" ? "Savol" : "Qoralama"}</span>
        </button>`).join("")}</div>` : ""}
      ${done < STEPS.length ? `
      <section class="card">
        <h2>Sozlash: ${done} / ${STEPS.length}</h2>
        <div class="progress"><i style="--w:${(done / STEPS.length) * 100}%"></i></div>
        <ul class="steps">${STEPS.map(([key, name, to]) => `
          <li class="${home.setup[key] ? "done" : ""}">
            <button class="step" type="button" data-act="step" data-go="${to}" ${home.setup[key] ? "disabled" : ""}>
              <span class="tick">${home.setup[key] ? icon(ICONS.check) : ""}</span>
              <span class="step-name">${esc(name)}</span>
              ${home.setup[key] ? "" : icon(ICONS.next)}
            </button>
          </li>`).join("")}</ul>
      </section>` : ""}
      <section class="card" id="mode-card">
        <h2>Javob rejimi</h2>
        <div class="segmented" style="--at:${MODES.indexOf(home.mode)}">
          <i></i>${MODES.map((m) => `<button type="button" class="${home.mode === m ? "on" : ""}" data-act="mode" data-mode="${m}">${MODE_LABELS[m]}</button>`).join("")}
        </div>
        <p class="hint" id="mode-hint">${MODE_HINTS[home.mode]}</p>
        <div class="row">
          <span class="hint">${home.paused_until ? `Pauza ${clockOf(home.paused_until)} gacha` : "Vaqtincha to'xtatish"}</span>
          <span>${home.paused_until
            ? '<button class="btn primary" type="button" data-act="pause" data-hours="0">Davom ettirish</button>'
            : [1, 3, 8].map((h) => `<button class="pill" type="button" data-act="pause" data-hours="${h}">${h} soat</button>`).join(" ")}</span>
        </div>
      </section>
      <div class="tiles">
        ${[["try", "💬", "Javobni sinash"], ["ai", "🪄", "AI ga buyruq"], ["news", "📰", "Yangiliklar"], ["game", "🎯", "O'yin"]].map(([to, mark, name]) => (
          `<button type="button" data-act="go" data-go="${to}"><span>${mark}</span>${name}</button>`)).join("")}
      </div>
      <div class="figures">
        <div class="figure"><b data-count="${home.week}">${home.week}</b><span>javob, 7 kunda</span></div>
        <div class="figure"><b data-count="${home.total}">${home.total}</b><span>javob jami</span></div>
        <div class="figure"><b data-count="${home.hours}">${home.hours}</b><span>soat tejaldi</span></div>
      </div>
      ${next ? `<section class="card">
        <h2>${next - home.total} ta javobdan keyin yangi marra</h2>
        <div class="progress"><i style="--w:${Math.round((home.total / next) * 100)}%"></i></div>
        <p class="hint">${home.total} / ${next}</p>
      </section>` : ""}
      ${home.gaps ? `<div class="list"><button class="item" type="button" data-act="go" data-go="kb">
        <span class="icon-tile">${icon(ICONS.chat)}</span>
        <span class="item-main"><span class="who">${home.gaps} ta savol takrorlanyapti</span><small>Javobini bir marta yozing, keyin bot o'zi javob beradi</small></span>
        ${icon(ICONS.next)}</button></div>` : ""}`;
  }

  // ------------------------------------------------------------ inbox
  const quickChips = (quick) => (quick.length ? `<div class="scroller">${quick.map((q) => (
    `<button class="pill" type="button" data-act="insert" data-text="${esc(q.answer)}">${esc(q.key)}</button>`)).join("")}</div>` : "");

  const questionCard = (q, quick) => `
    <article class="card" data-search>
      <div class="row" style="margin-top:0"><span class="who">${esc(q.who || "Mijoz")}</span><span class="chip warn">Javob kutilmoqda</span></div>
      <p class="bubble them">${esc(q.text)}</p>
      <form class="composer" data-form="reply" data-id="${esc(q.id)}">
        ${quickChips(quick)}
        <textarea name="text" rows="1" maxlength="4000" placeholder="Javob yozing" aria-label="Javob" required></textarea>
        <label class="learn"><input type="checkbox" name="learn">Shu javobni bot ham eslab qolsin</label>
        <div class="row">
          <button class="btn quiet" type="button" data-act="dismiss" data-id="${esc(q.id)}">Yopish</button>
          <button class="btn primary" type="submit">Yuborish</button>
        </div>
      </form>
    </article>`;

  const draftCard = (d) => `
    <article class="card" data-search>
      <div class="row" style="margin-top:0"><span class="who">${esc(d.who || "Mijoz")}</span><span class="chip">Bot javob tayyorladi</span></div>
      ${d.question ? `<p class="bubble them">${esc(d.question)}</p>` : ""}
      <form class="composer" data-form="draft" data-id="${esc(d.id)}">
        <textarea name="text" rows="2" maxlength="4000" aria-label="Javob matni" required>${esc(d.text)}</textarea>
        <div class="row">
          <button class="btn quiet" type="button" data-act="discard" data-id="${esc(d.id)}">Rad etish</button>
          <span>
            <button class="btn" type="submit">Saqlash</button>
            <button class="btn primary" type="button" data-act="send" data-id="${esc(d.id)}">Yuborish</button>
          </span>
        </div>
      </form>
    </article>`;

  const searchBox = (label) => `<input type="search" id="search" placeholder="${label}" aria-label="${label}">`;

  async function renderInbox() {
    const data = await api("GET", "/inbox");
    const total = data.drafts.length + data.questions.length;
    badge(total);
    inboxIds = [...data.drafts, ...data.questions].map((x) => x.id);
    if (!total) return empty("Kutayotgan xabar yo'q", "Bot javob bera olmagan yoki tasdiq so'ragan xabarlar shu yerga tushadi.");
    return `
      ${total > 3 ? searchBox("Ism yoki matn bo'yicha qidirish") : ""}
      ${data.drafts.length > 1 ? `<button class="btn primary wide bulk" type="button" data-act="send-all" data-ids="${esc(data.drafts.map((d) => d.id).join(","))}">Hammasini yuborish (${data.drafts.length})</button>` : ""}
      ${data.drafts.length ? `<h2 class="section-title">Tasdiqlash uchun</h2>${data.drafts.map(draftCard).join("")}` : ""}
      ${data.questions.length ? `<h2 class="section-title">Sizdan javob kutyapti</h2>${data.questions.map((q) => questionCard(q, data.quick)).join("")}` : ""}`;
  }

  // ------------------------------------------------------------ customers
  let onlyWaiting = false;

  async function renderCustomers() {
    const { customers, total } = await api("GET", "/customers");
    if (!total) return empty("Hali mijoz yo'q", "Mijoz biznes chatingizga yozishi bilan u shu ro'yxatda paydo bo'ladi.");
    const rows = onlyWaiting ? customers.filter((c) => c.waiting) : customers;
    return `
      ${searchBox("Ism, matn yoki eslatma bo'yicha qidirish")}
      <div class="chips">
        <button class="pill" type="button" data-act="filter">${onlyWaiting ? "Hammasini ko'rsatish" : "Faqat javob kutayotganlar"}</button>
        <button class="pill" type="button" data-act="copy-list">Ro'yxatni nusxalash</button>
      </div>
      ${rows.length ? `<div class="list">${rows.map((c) => `
        <button class="item" type="button" data-act="customer" data-id="${esc(c.chat_id)}" data-search>
          <span class="avatar">${initial(c.name)}</span>
          <span class="item-main">
            <span class="who">${esc(c.name || "Ismsiz mijoz")}</span>
            <small>${c.last_role === "owner" ? "Siz: " : ""}${esc(c.last || "Xabar saqlanmagan")}</small>
            ${c.note ? `<small>Eslatma: ${esc(c.note)}</small>` : ""}
          </span>
          ${c.waiting ? '<span class="chip warn">Kutyapti</span>' : c.muted ? '<span class="chip">Jim</span>' : ""}
        </button>`).join("")}</div>` : empty("Hech kim kutmayapti", "Barcha mijozlarga javob berilgan.")}`;
  }

  let openChat = null;

  async function openCustomer(id) {
    openChat = id;
    sheet.innerHTML = '<div class="skeleton tall"></div>';
    sheet.inert = false;
    sheet.classList.add("open");
    backdrop.classList.add("open");
    if (tg && tg.BackButton) tg.BackButton.show();
    await fillCustomer();
  }

  async function fillCustomer() {
    const id = openChat;
    try {
      const [c, inbox] = await Promise.all([api("GET", `/customers/${id}`), api("GET", "/inbox")]);
      if (id !== openChat) return;
      const questions = inbox.questions.filter((q) => q.chat_id === id);
      const drafts = inbox.drafts.filter((d) => d.chat_id === id);
      sheet.innerHTML = `
        <div class="sheet-head">
          <span class="avatar">${initial(c.name)}</span>
          <div><h2>${esc(c.name || "Ismsiz mijoz")}</h2><span class="hint">${c.muted ? "Bot bu chatda jim turibdi" : "Oxirgi xabarlar"}</span></div>
          <button class="btn quiet" type="button" data-act="close">Yopish</button>
        </div>
        ${c.history.map((m) => `<p class="bubble ${m.role === "owner" ? "me" : "them"}">${esc(m.text)}</p>`).join("") || '<p class="hint">Saqlangan yozishma yo\'q.</p>'}
        ${drafts.map(draftCard).join("")}
        ${questions.map((q) => questionCard(q, inbox.quick)).join("")}
        <form data-form="note" data-id="${esc(id)}">
          <label>Eslatma, faqat siz ko'rasiz
            <textarea name="note" rows="2" maxlength="500" placeholder="Masalan: chegirma so'radi">${esc(c.note)}</textarea>
          </label>
          <div class="row">
            <button class="btn" type="button" data-act="mute" data-muted="${c.muted ? "0" : "1"}">${c.muted ? "Botni qayta yoqish" : "Bot 24 soat jim tursin"}</button>
            <button class="btn primary" type="submit">Saqlash</button>
          </div>
        </form>`;
      restore(sheet);
    } catch (err) {
      if (id === openChat) sheet.innerHTML = empty("Mijoz ochilmadi", err.message, '<button class="btn" type="button" data-act="close">Yopish</button>');
    }
  }

  function closeSheet() {
    openChat = null;
    sheet.classList.remove("open");
    backdrop.classList.remove("open");
    sheet.inert = true;
    if (tg && tg.BackButton && !isSub(current)) tg.BackButton.hide();
  }

  // ------------------------------------------------------------ knowledge base
  function meter(text) {
    const value = String(text || "").replace(/[‘’ʻʼ`]/g, "'");
    const found = Object.entries(TOPICS).map(([name, re]) => [name, re.test(value)]);
    const percent = found.filter(([, ok]) => ok).length * 20;
    return `<span class="who">To'liqlik: ${percent}%</span>
      <div class="progress"><i style="--w:${percent}%"></i></div>
      <div class="chips">${found.map(([name, ok]) => `<span class="chip ${ok ? "got" : ""}">${ok ? "✓" : "+"} ${name}</span>`).join("")}</div>`;
  }

  async function renderKb() {
    const [data, gaps, quick, profile] = await Promise.all([api("GET", "/kb"), api("GET", "/gaps"), api("GET", "/quick"), api("GET", "/profile")]);
    const profileLabels = Object.fromEntries(profile.profiles.map((p) => [p.key, p.title]));
    return `
      <section class="card">
        <h2>Biznes sohasi</h2>
        <p class="hint">Bot shu soha so'zlari bilan javob beradi. Bo'sh bilim bazasiga shu soha shabloni qo'yiladi.</p>
        <form data-form="profile">
          <label>Soha<select name="key">${options(profileLabels, profile.profile)}</select></label>
          <div class="row end"><button class="btn primary" type="submit">Saqlash</button></div>
        </form>
        <form data-form="greet">
          <label>Yangi mijozga salom<select name="on">${options({ "1": "Yoqilgan", "0": "O'chirilgan" }, profile.greet ? "1" : "0")}</select></label>
          <p class="hint">Yoqilsa, mijoz birinchi marta yozganda qisqa salom yuboriladi. Bu javob hisoblanmaydi.</p>
          <div class="row end"><button class="btn" type="submit">Saqlash</button></div>
        </form>
      </section>
      ${gaps.items.length ? `
      <section class="card">
        <h2>Ko'p so'ralgan, javobi yo'q</h2>
        <p class="hint">Javob yozing: u bilim bazasiga qo'shiladi.</p>
        ${gaps.items.map((g) => `
          <form data-form="gap" data-id="${esc(g.question)}">
            <div class="row"><span class="who">${esc(g.question)}</span><span class="chip warn">${esc(g.count)} marta</span></div>
            <div class="row"><textarea name="answer" rows="1" maxlength="1000" placeholder="Javob" aria-label="Javob: ${esc(g.question)}" required></textarea></div>
            <div class="row end"><button class="btn primary" type="submit">Qo'shish</button></div>
          </form>`).join("")}
      </section>` : ""}
      <section class="card">
        <h2>Biznesingiz haqida</h2>
        <p class="hint">Bot faqat shu matndagi ma'lumot bilan javob beradi.</p>
        <div id="meter">${meter(data.info)}</div>
        ${data.info ? "" : `<p class="hint">Tayyor shablondan boshlang, keyin o'zingizga moslang:</p>
          <div class="chips">${TEMPLATE_KEYS.map(([key, name]) => `<button class="pill" type="button" data-act="apply-tpl" data-key="${key}">${esc(name)}</button>`).join("")}</div>`}
        <form data-form="kb">
          <div class="scroller">${Object.keys(SNIPPETS).map((k) => `<button class="pill" type="button" data-act="snippet" data-snippet="${k}">+ ${k}</button>`).join("")}</div>
          <textarea name="info" rows="8" maxlength="${Math.max(data.limit, data.info.length)}" data-limit="${data.limit}" aria-label="Biznes ma'lumoti">${esc(data.info)}</textarea>
          <div class="row"><span class="hint" id="length">${data.info.length} / ${data.limit}</span><button class="btn primary" type="submit">Saqlash</button></div>
        </form>
      </section>
      <section class="card">
        <h2>Tayyor javoblar</h2>
        <p class="hint">Xabarda kalit so'z uchrasa, bot aynan shu javobni beradi.</p>
        ${quick.items.map((q) => `
          <div class="row">
            <span class="item-main"><span class="who">${esc(q.key)}</span><small>${esc(q.answer)}</small></span>
            <button class="btn quiet" type="button" data-act="del-quick" data-key="${esc(q.key)}">O'chirish</button>
          </div>`).join("")}
        ${quick.premium ? `
          <form data-form="quick">
            <label>Kalit so'z<input name="key" maxlength="50" placeholder="narx" required></label>
            <label>Javob<textarea name="answer" rows="2" maxlength="1000" required></textarea></label>
            <div class="row"><span class="hint">${quick.items.length} / ${quick.limit}</span><button class="btn primary" type="submit">Qo'shish</button></div>
          </form>` : `<p class="hint">Yangi tayyor javob qo'shish pullik tarifda ishlaydi.</p>${goButton("tariffs", "Tariflarni ko'rish", "")}`}
      </section>`;
  }

  // ------------------------------------------------------------ "more" and its screens
  const MORE = [
    ["ai", "AI ga buyruq", "Nima kerakligini yozing, bot o'zi bajaradi", "M12 3l2 6 6 2-6 2-2 6-2-6-6-2 6-2z"],
    ["try", "Javobni sinash", "Bot mijozga nima deyishini oldindan ko'ring", ICONS.chat],
    ["news", "Yangiliklar", "So'nggi e'lon va videolar", "M5 4h14v16H5zM8 8h8M8 12h8M8 16h5"],
    ["game", "Savol ovchisi", "Otishma o'yin: savollarga javob oting", "M12 3l7 17-7-4-7 4z"],
    ["guide", "Qo'llanma", "Barcha funksiyalar qanday ishlaydi", "M12 6c-2-2-5-2-8-1v13c3-1 6-1 8 1 2-2 5-2 8-1V5c-3-1-6-1-8 1z"],
    ["stats", "Statistika", "Javoblar va haftalik xulosa", ICONS.stats],
    ["schedule", "Ish vaqti", "Bot qachon javob berishini belgilang", ICONS.clock],
    ["groups", "Guruhlar", "Moderatsiya, AI javobi va tungi rejim", ICONS.groups],
    ["post", "Kunlik post", "Guruhga har kuni avtomatik xabar", ICONS.post],
    ["tariffs", "Tariflar", "Narxlar va imkoniyatlar", ICONS.star],
  ];

  const PALETTES = [["emerald", "Zumrad", "#10b981"], ["violet", "Binafsha", "#7c5cff"], ["sunset", "Quyosh", "#f76707"],
    ["ocean", "Okean", "#0b7bd1"], ["ruby", "Yoqut", "#d6336c"], ["midnight", "Kumush", "#64748b"]];
  const currentPalette = () => document.documentElement.dataset.palette || "emerald";

  async function renderMore() {
    return `<section class="card palette-card"><h2>Mavzu rangi</h2><p class="hint">Ilova rangini tanlang. Tanlov saqlanadi.</p>
      <div class="swatches" role="group" aria-label="Mavzu rangi">${PALETTES.map(([id, name, c]) => `
        <button type="button" class="swatch" data-act="palette" data-palette="${id}" aria-pressed="${currentPalette() === id}" style="--c:${c}">
          <i></i><span>${name}</span>
        </button>`).join("")}</div>
    </section>
    <div class="list">${MORE.map(([to, name, text, path]) => `
      <button class="item" type="button" data-act="go" data-go="${to}">
        <span class="icon-tile">${icon(path)}</span>
        <span class="item-main"><span class="who">${name}</span><small>${text}</small></span>
        ${icon(ICONS.next)}
      </button>`).join("")}</div>`;
  }

  function chart(days, key, cls, unit) {
    const max = Math.max(1, ...days.map((d) => d[key]));
    return `<div class="chart">${days.map((d, i) => `
      <button type="button" class="bar ${cls}" data-act="bar" data-text="${esc(d.day.slice(5))}: ${d[key]} ${unit}">
        <span>${d[key] || ""}</span><i style="--h:${Math.round((d[key] / max) * 90)}px;--d:${i}"></i><span>${WEEKDAYS[new Date(d.day + "T12:00:00").getDay()]}</span>
      </button>`).join("")}</div>`;
  }

  async function renderStats() {
    const s = await api("GET", "/stats");
    return `
      <div class="figures">
        <div class="figure"><b data-count="${s.today}">${s.today}</b><span>bugun</span></div>
        <div class="figure"><b data-count="${s.week}">${s.week}</b><span>7 kunda</span></div>
        <div class="figure"><b data-count="${s.total}">${s.total}</b><span>jami</span></div>
        <div class="figure"><b>${s.rate_week == null ? "—" : s.rate_week + "%"}</b><span>javob ulushi</span></div>
        <div class="figure"><b data-count="${s.missed}">${s.missed}</b><span>javobsiz, 7 kunda</span></div>
        <div class="figure"><b data-count="${s.hours}">${s.hours}</b><span>soat tejaldi</span></div>
      </div>
      <section class="card"><h2>Yuborilgan javoblar</h2>${chart(s.days, "count", "", "ta javob")}</section>
      <section class="card"><h2>Javobsiz qolgan savollar</h2>${s.missed ? chart(s.days, "missed", "missed", "ta savol") : '<p class="hint">So\'nggi 7 kunda javobsiz savol bo\'lmagan.</p>'}</section>`;
  }

  async function renderSchedule() {
    const s = await api("GET", "/schedule");
    return `
      <section class="card">
        <p class="hint">Bot ish vaqtiga qarab qachon javob berishini belgilang.</p>
        <form data-form="schedule">
          <div class="pair">
            <label>Boshlanish<input type="time" name="work_start" value="${esc(s.work_start)}"></label>
            <label>Tugash<input type="time" name="work_end" value="${esc(s.work_end)}"></label>
          </div>
          <label>Qachon javob berilsin<select name="reply_when">${options(REPLY_LABELS, s.reply_when)}</select></label>
          <div class="row">
            <button class="btn quiet" type="button" data-act="clear-schedule">Tozalash</button>
            <button class="btn primary" type="submit">Saqlash</button>
          </div>
        </form>
      </section>`;
  }

  const toggle = (name, label, on) => `<label class="switch"><span>${label}</span><input type="checkbox" name="${name}" ${on ? "checked" : ""}></label>`;
  const noGroups = () => empty("Guruh yo'q", "Botni guruhingizga admin qilib qo'shing. Guruhlar Business tarifida ishlaydi.");

  async function renderGroups() {
    const { groups, profiles } = await api("GET", "/groups");
    if (!groups.length) return noGroups();
    const profileLabels = { "": "Egasining sohasi", ...Object.fromEntries(profiles.map((p) => [p.key, p.title])) };
    return groups.map((g) => `
      <article class="card">
        <div class="row" style="margin-top:0"><h2>${esc(g.title)}</h2><span class="chip">${esc(g.deleted)} ta o'chirildi</span></div>
        <form data-form="settings" data-id="${esc(g.chat_id)}">
          <label>Soha<select name="profile">${options(profileLabels, g.profile || "")}</select></label>
          ${toggle("swear", "So'kinishni o'chirish", g.swear)}
          ${toggle("links", "Havolalarni o'chirish", g.links)}
          ${toggle("flood", "Floodni to'xtatish", g.flood)}
          ${toggle("clean", "Kirdi-chiqdi xabarlarini tozalash", g.clean)}
          <label>AI javobi<select name="mode">${options(GROUP_MODE_LABELS, g.mode)}</select></label>
          <div class="row end"><button class="btn primary" type="submit">Saqlash</button></div>
        </form>
        <form data-form="night" data-id="${esc(g.chat_id)}">
          <div class="pair">
            <label>Tungi rejim boshi<input type="time" name="start" value="${esc(g.night_start)}"></label>
            <label>Tungi rejim oxiri<input type="time" name="end" value="${esc(g.night_end)}"></label>
          </div>
          <div class="row end"><button class="btn" type="submit">Tungi rejimni saqlash</button></div>
        </form>
      </article>`).join("");
  }

  async function renderPost() {
    const { groups } = await api("GET", "/groups");
    if (!groups.length) return noGroups();
    return groups.map((g) => `
      <article class="card">
        <div class="row" style="margin-top:0"><h2>${esc(g.title)}</h2><span class="chip">${g.daily_time ? "Har kuni " + esc(g.daily_time) : "Rejalashtirilmagan"}</span></div>
        <form data-form="post" data-id="${esc(g.chat_id)}">
          <label>Vaqt<input type="time" name="time" value="${esc(g.daily_time)}" required></label>
          <label>Matn<textarea name="text" rows="3" maxlength="2000" required>${esc(g.daily_text)}</textarea></label>
          <div class="row">
            <button class="btn quiet" type="button" data-act="clear-post" data-id="${esc(g.chat_id)}">O'chirish</button>
            <button class="btn primary" type="submit">Saqlash</button>
          </div>
        </form>
      </article>`).join("");
  }

  const meterRow = (label, row) => `
    <div class="row"><span class="hint">${label}</span><span class="hint">${esc(row.used)} / ${esc(row.limit)}</span></div>
    <div class="progress"><i style="--w:${Math.min(100, Math.round((row.used / row.limit) * 100))}%"></i></div>`;

  async function renderTariffs() {
    const a = await api("GET", "/account");
    const until = a.expires ? new Date(a.expires * 1000).toLocaleDateString("uz-UZ") : "";
    return `
      <section class="hero">
        <span class="status ${a.plan === "free" ? "idle" : ""}"><i></i>${a.plan === "free" ? "Bepul tarif" : "Faol tarif"}</span>
        <h2>${esc(a.name)}</h2>
        <p>${until ? `${esc(until)} gacha, ${esc(a.days_left)} kun qoldi` : "Imkoniyatni kengaytirish uchun tarif tanlang."}</p>
        ${a.trial ? `<button class="btn primary" type="button" data-act="trial">${esc(a.trial_days)} kun bepul sinash</button>` : ""}
      </section>
      <section class="card">
        <h2>Bugungi limit</h2>
        ${meterRow("Mijozlarga javob", a.usage.reply)}
        ${meterRow("AI suhbat", a.usage.chat)}
        ${meterRow("AI buyruq", a.usage.agent)}
      </section>
      <p class="hint">To'lov faqat botda: «Tariflar» bo'limidan sotib olinadi.</p>
      ${a.plans.map((p) => `
      <article class="card plan ${p.current ? "current" : ""}">
        <div class="row" style="margin-top:0"><h2>${esc(p.name)}</h2><span class="price">${esc(p.price)} ⭐<small> / ${esc(a.days)} kun</small></span></div>
        <ul class="features">
          <li>Kuniga ${esc(p.replies)} ta javob, ${esc(p.info)} belgi bilim</li>
          <li>Kuniga ${esc(p.chats)} ta AI suhbat, ${esc(p.commands)} ta buyruq</li>
          ${p.features.map((f) => `<li class="${f.on ? "" : "off"}">${esc(f.name)}</li>`).join("")}
        </ul>
        ${p.available && a.bot_link ? `<button class="btn primary wide" type="button" data-act="open-bot" data-url="${esc(a.bot_link)}">${p.current ? "Botda uzaytirish" : "Botda sotib olish"}</button>` : ""}
      </article>`).join("")}
      <section class="card">
        <h2>Do'st taklif qiling</h2>
        <p>Do'stingiz botga birinchi marta to'lov qilsa, sizga ${esc(a.invite.days)} kun qo'shiladi. Hozircha taklif qilganlar: ${esc(a.invite.friends)}.</p>
        ${a.invite.link ? `<div class="row end"><button class="btn primary" type="button" data-act="copy-invite" data-url="${esc(a.invite.link)}">Havolani nusxalash</button></div>` : ""}
      </section>
      <section class="card">
        <h2>Promokod</h2>
        <form data-form="promo">
          <input name="code" maxlength="32" placeholder="Kodni kiriting" aria-label="Promokod" required autocomplete="off">
          <div class="row end"><button class="btn primary" type="submit">Faollashtirish</button></div>
        </form>
      </section>`;
  }

  // ------------------------------------------------------------ reply test
  let lastTry = null;

  const tryResult = (r) => `
    <p class="bubble them">${esc(r.question)}</p>
    ${r.answered ? `<p class="bubble me">${esc(r.reply)}</p>` : `<p class="hint">Bot javob bermaydi, savol sizga yuboriladi. ${esc(r.why || "")}</p>`}
    <div class="chips"><span class="chip ${r.answered ? "got" : "warn"}">${r.source === "quick" ? "Tayyor javob" : `AI ishonchi: ${esc(r.confidence)}%`}</span></div>`;

  async function renderTry() {
    return `
      <section class="card">
        <h2>Javobni sinab ko'rish</h2>
        <p class="hint">Mijoz kabi savol yozing. Hech kimga hech narsa yuborilmaydi. AI javobi kunlik limitdan 1 ta oladi.</p>
        <form data-form="try">
          <textarea name="text" rows="2" maxlength="500" placeholder="Masalan: kurs narxi qancha?" aria-label="Savol" required></textarea>
          <div class="row end"><button class="btn primary" type="submit">Tekshirish</button></div>
        </form>
      </section>
      ${lastTry ? `<section class="card">${tryResult(lastTry)}</section>` : ""}`;
  }

  // ------------------------------------------------------------ news, AI commands, guide, game
  const KIND_LABELS = { video: "🎬 Video", photo: "🖼 Rasm", animation: "🎞 GIF", document: "📎 Fayl", audio: "🎵 Audio", voice: "🎤 Ovozli xabar", video_note: "⭕ Video xabar" };

  async function renderNews() {
    const { items } = await api("GET", "/news");
    if (!items.length) return empty("Yangilik yo'q", "Yangi e'lonlar shu yerda ko'rinadi.");
    return items.map((p) => `
      <article class="card">
        <div class="row" style="margin-top:0"><span class="chip">${esc(KIND_LABELS[p.kind] || "📝 Xabar")}</span><span class="hint">${esc(p.at.slice(0, 10))}</span></div>
        ${p.text ? `<p class="post-text">${esc(p.text)}</p>` : ""}
        ${p.kind === "text" ? "" : `<div class="row end"><button class="btn primary" type="button" data-act="news-send" data-id="${esc(p.id)}">Botga yuborib ko'rish</button></div>`}
      </article>`).join("");
  }

  const EXAMPLES = ["Guruhim haqida hisobot ber", "Chatlar haqida hisobot", "Javob kutayotganlarni ko'rsat", "Ish vaqtini 09:00-18:00 qil", "Botni 1 soatga to'xtat"];

  async function renderAi() {
    return `
      <section class="card">
        <h2>AI ga buyruq</h2>
        <p class="hint">Oddiy so'z bilan yozing. Natija va tasdiqlash tugmalari botdagi chatga keladi.</p>
        <form data-form="agent">
          <div class="scroller">${EXAMPLES.map((x) => `<button class="pill" type="button" data-act="insert" data-text="${esc(x)}">${esc(x)}</button>`).join("")}</div>
          <textarea name="text" rows="3" maxlength="2000" placeholder="Masalan: guruhda havolalarni taqiqla" aria-label="Buyruq" required></textarea>
          <div class="row end"><button class="btn primary" type="submit">Bajarish</button></div>
        </form>
      </section>
      ${tg && tg.close ? '<button class="btn wide" type="button" data-act="to-chat">Botga o\'tish</button>' : ""}`;
  }

  async function renderGuide() {
    const { chapters } = await api("GET", "/guide");
    return chapters.map((c) => `<details class="card guide"><summary>${esc(c.title)}</summary><p>${esc(c.body)}</p></details>`).join("");
  }

  async function renderGame() {
    const data = await api("GET", "/game");
    return `
      <section class="hero">
        <h2>Savol ovchisi</h2>
        <p>Mijoz savollari yog'ilyapti. Javob otib, hammasiga ulguring!</p>
        <button class="btn" type="button" data-act="play" data-best="${esc(data.best)}">▶ O'ynash</button>
      </section>
      <div class="figures">
        <div class="figure"><b>${esc(data.best)}</b><span>rekordingiz</span></div>
        <div class="figure"><b>${data.rank || "—"}</b><span>o'rningiz</span></div>
        <div class="figure"><b>${esc(data.players)}</b><span>o'yinchi</span></div>
      </div>
      ${data.top.length ? `<div class="list">${data.top.map((row, i) => `
        <div class="item"><span class="avatar">${i + 1}</span><span class="item-main"><span class="who">${esc(row.score)} ball</span><small>${row.mine ? "Siz" : "O'yinchi"}</small></span></div>`).join("")}</div>` : ""}`;
  }

  function play(best) {
    closeSheet();
    try { tg?.disableVerticalSwipes?.(); } catch (_) { /* eski Telegram versiyalari */ }
    if (tg && tg.BackButton) tg.BackButton.show();
    window.StoryGame.open({
      best,
      haptic,
      onEnd: (score) => api("POST", "/game/score", { score }),
      onClose: () => {
        try { tg?.enableVerticalSwipes?.(); } catch (_) { /* eski Telegram versiyalari */ }
        show(current, true);
      },
    });
  }

  // ------------------------------------------------------------ navigation
  const screens = {
    home: [renderHome, "Bugun"], inbox: [renderInbox, "Xabarlar"], customers: [renderCustomers, "Mijozlar"],
    kb: [renderKb, "Bilim bazasi"], more: [renderMore, "Yana"], stats: [renderStats, "Statistika"],
    schedule: [renderSchedule, "Ish vaqti"], groups: [renderGroups, "Guruhlar"], post: [renderPost, "Kunlik post"],
    tariffs: [renderTariffs, "Tariflar"], try: [renderTry, "Javobni sinash"], news: [renderNews, "Yangiliklar"], ai: [renderAi, "AI ga buyruq"],
    guide: [renderGuide, "Qo'llanma"], game: [renderGame, "Savol ovchisi"],
  };
  const order = [...tabs.querySelectorAll("button")].map((b) => b.dataset.tab);
  const isSub = (name) => !order.includes(name);
  const tabOf = (name) => (isSub(name) ? "more" : name);
  let current = "home";
  let ticket = 0;

  async function show(name, quiet = false) {
    const dir = Math.sign(order.indexOf(tabOf(name)) - order.indexOf(tabOf(current))) || (isSub(name) ? 1 : 0);
    const mine = ++ticket;
    const top = view.scrollTop;
    const same = current === name;
    current = name;
    const [render, title] = screens[name];
    const heading = $("title");
    if (heading.textContent !== title) {
      heading.textContent = title;
      heading.classList.remove("swap");
      void heading.offsetWidth; // animatsiya qaytadan boshlansin
      heading.classList.add("swap");
    }
    $("back").hidden = !isSub(name);
    if (tg && tg.BackButton) isSub(name) || openChat ? tg.BackButton.show() : tg.BackButton.hide();
    tabs.style.setProperty("--at", order.indexOf(tabOf(name)));
    tabs.querySelectorAll("button").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabOf(name)));
    if (!initData) {
      view.innerHTML = empty("Telegram ichidan oching", "Bu sahifa botning menyu tugmasi orqali ishlaydi.");
      return;
    }
    if (!quiet) view.innerHTML = '<div class="skeleton tall"></div><div class="skeleton"></div>';
    let html;
    try {
      html = await render();
    } catch (err) {
      if (mine !== ticket) return;
      if (quiet) return void toast(err.message, false); // ekrandagi matn o'z joyida qoladi
      view.innerHTML = empty("Sahifa yuklanmadi", err.message, '<button class="btn primary" type="button" data-act="retry">Qayta urinish</button>');
      return;
    }
    if (mine !== ticket) return; // boshqa bo'limga o'tib ketilgan
    // javob kutilayotganda yozilgan qidiruv ham saqlanadi
    const query = quiet && same ? view.querySelector("#search")?.value : "";
    view.style.setProperty("--dir", dir);
    view.classList.toggle("enter", !quiet);
    view.innerHTML = html;
    [...view.children].forEach((el, i) => el.style.setProperty("--i", Math.min(i, 6)));
    restore(view);
    const search = view.querySelector("#search");
    if (query && search) {
      search.value = query;
      search.dispatchEvent(new Event("input", { bubbles: true }));
    }
    const info = view.querySelector('[name="info"]');
    if (info) updateInfo(info);
    if (!quiet) countUp();
    view.scrollTop = quiet ? top : 0;
  }

  function updateInfo(t) {
    $("length").textContent = `${t.value.length} / ${t.dataset.limit}`;
    $("meter").innerHTML = meter(t.value);
  }

  function countUp() {
    if (calm()) return;
    view.querySelectorAll("[data-count]").forEach((el) => {
      const end = Number(el.dataset.count);
      if (!end) return;
      const digits = Number.isInteger(end) ? 0 : 1; // 0.3 soat 0 ga aylanib qolmasin
      const start = performance.now();
      const step = (now) => {
        const p = Math.max(0, Math.min(1, (now - start) / 700));
        el.textContent = p < 1 ? (end * (1 - (1 - p) ** 3)).toFixed(digits) : String(end);
        if (p < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    });
  }

  const refresh = () => Promise.all([show(current, true), openChat ? fillCustomer() : null]);

  // ------------------------------------------------------------ actions
  /** The sent text rises out of the composer, then its card folds away. */
  async function sendOff(el, text) {
    const card = el.closest("article.card");
    if (!card || calm()) return;
    if (text) {
      const box = card.querySelector("textarea").getBoundingClientRect();
      const bubble = document.createElement("p");
      bubble.className = "bubble me flying";
      bubble.textContent = text.slice(0, 120);
      bubble.style.right = `${Math.max(8, innerWidth - box.right)}px`;
      bubble.style.top = `${box.top}px`;
      document.body.append(bubble);
      setTimeout(() => bubble.remove(), 620);
    }
    card.style.setProperty("--height", `${card.offsetHeight}px`);
    card.classList.add("leave");
    await new Promise((done) => setTimeout(done, 360));
  }

  async function copy(text, message) {
    try {
      await navigator.clipboard.writeText(text);
      toast(message);
    } catch (_) {
      toast("Nusxa olib bo'lmadi", false);
    }
  }

  // send-all sends to customers: it needs the same second tap as a deletion
  const DESTRUCTIVE = ["discard", "dismiss", "clear-schedule", "clear-post", "del-quick", "send-all"];

  const LOCAL = {
    retry: () => show(current),
    palette: (el) => { haptic("tap"); setPalette(el.dataset.palette, true); },
    play: (el) => play(Number(el.dataset.best) || 0),
    "to-chat": () => tg.close(),
    // To'lov faqat botda: Mini App faqat bot havolasini ochadi
    "open-bot": (el) => (tg && tg.openTelegramLink ? tg.openTelegramLink(el.dataset.url) : window.open(el.dataset.url, "_blank")),
    "copy-invite": (el) => copy(el.dataset.url, "Taklif havolasi nusxalandi"),
    go: (el) => { closeSheet(); show(el.dataset.go); },
    close: closeSheet,
    bar: (el) => toast(el.dataset.text),
    filter: () => { onlyWaiting = !onlyWaiting; show(current, true); },
    customer: (el) => openCustomer(el.dataset.id),
    step: (el) => {
      if (el.dataset.go === "mode") $("mode-card").scrollIntoView({ behavior: "smooth", block: "center" });
      else if (el.dataset.go === "help") toast("Telegram → Sozlamalar → Telegram Business → Chatbotlar bo'limida botni qo'shing", false);
      else show(el.dataset.go);
    },
    insert: (el) => {
      const t = el.closest("form").querySelector("textarea");
      t.value = el.dataset.text;
      t.dispatchEvent(new Event("input", { bubbles: true }));
    },
    snippet: (el) => {
      const t = view.querySelector('[name="info"]');
      t.value = (t.value.trim() ? t.value.trimEnd() + "\n\n" : "") + SNIPPETS[el.dataset.snippet];
      t.dispatchEvent(new Event("input", { bubbles: true }));
      t.focus();
    },
    "copy-list": () => {
      const names = [...view.querySelectorAll(".item[data-search]:not([hidden]) .who")].map((w) => w.textContent);
      copy(names.join("\n"), `${names.length} ta ism nusxalandi`);
    },
  };

  const REMOTE = {
    async trial() {
      await api("POST", "/account/trial", {});
      toast("Sinov muddati yoqildi");
    },
    async "news-send"(el) {
      await api("POST", `/news/${el.dataset.id}/send`, {});
      toast("Botdagi chatga yuborildi");
    },
    // Tasdiqlangan javoblarni ketma-ket yuboradi: har biri alohida xabar, biri xato bersa qolganlari davom etadi
    "send-all": async (el) => {
      const ids = (el.dataset.ids || "").split(",").filter(Boolean);
      let sent = 0;
      for (const id of ids) {
        // ekranda tahrirlangan, lekin saqlanmagan matn yuboriladi, eskisi emas
        const field = view.querySelector(`form[data-form="draft"][data-id="${id}"] textarea`);
        const text = field ? field.value.trim() : null;
        if (text === "") continue; // o'chirib tashlangan matn o'rniga eskisini yubormaymiz
        try {
          await api("POST", `/drafts/${id}/send`, text === null ? {} : { text });
          sent += 1;
          forget(`draft:${id}:`);
        } catch (_) { /* bu javob yuborilmadi, qolganlari davom etadi */ }
      }
      const all = sent === ids.length;
      haptic(all ? "success" : "warning");
      toast(all ? `${sent} ta javob yuborildi` : `${sent} ta yuborildi, ${ids.length - sent} tasi yuborilmadi`, all);
    },
    async send(el) {
      const text = el.closest("form").querySelector('[name="text"]').value.trim();
      if (!text) throw new Error("Javob matni bo'sh");
      await api("POST", `/drafts/${el.dataset.id}/send`, { text });
      forget(`draft:${el.dataset.id}:`);
      toast("Javob yuborildi");
      await sendOff(el, text);
    },
    async discard(el) {
      await api("POST", `/drafts/${el.dataset.id}/discard`, {});
      forget(`draft:${el.dataset.id}:`);
      toast("Javob o'chirildi");
      await sendOff(el);
    },
    async dismiss(el) {
      await api("POST", `/questions/${el.dataset.id}/dismiss`, {});
      forget(`reply:${el.dataset.id}:`);
      toast("Savol yopildi");
      await sendOff(el);
    },
    async mode(el) {
      const mode = el.dataset.mode;
      await api("POST", "/mode", { mode });
      const bar = el.parentElement;
      bar.style.setProperty("--at", MODES.indexOf(mode));
      bar.querySelectorAll("button").forEach((b) => b.classList.toggle("on", b === el));
      $("mode-hint").textContent = MODE_HINTS[mode];
      haptic("success");
      await new Promise((done) => setTimeout(done, 420)); // surgich joyiga yetsin
    },
    async pause(el) {
      await api("POST", "/pause", { hours: Number(el.dataset.hours) });
      toast(el.dataset.hours === "0" ? "Bot yana ishlayapti" : `Bot ${el.dataset.hours} soatga to'xtadi`);
    },
    async mute(el) {
      const muted = el.dataset.muted === "1";
      await api("POST", `/customers/${openChat}/mute`, { muted });
      toast(muted ? "Bot bu chatda 24 soat jim turadi" : "Bot yana javob beradi");
    },
    async "apply-tpl"(el) {
      await api("POST", `/templates/${el.dataset.key}`);
      forget("kb:");
      toast("Shablon qo'shildi. O'zingizga moslang");
    },
    async "del-quick"(el) {
      await api("POST", "/quick/delete", { key: el.dataset.key });
      toast("Tayyor javob o'chirildi");
    },
    async "clear-schedule"() {
      await api("POST", "/schedule", { work_start: "", work_end: "", reply_when: "" });
      forget("schedule:");
      toast("Ish vaqti tozalandi");
    },
    async "clear-post"(el) {
      await api("POST", `/groups/${el.dataset.id}/post`, { time: "", text: "" });
      forget(`post:${el.dataset.id}:`);
      toast("Kunlik post o'chirildi");
    },
  };

  async function onClick(e) {
    const el = e.target.closest("[data-act]");
    if (!el || el.disabled) return;
    const act = el.dataset.act;
    if (LOCAL[act]) return void LOCAL[act](el);
    if (!REMOTE[act]) return;
    // O'chiruvchi amallar ikki marta bosishni talab qiladi
    if (DESTRUCTIVE.includes(act) && !el.classList.contains("armed")) {
      const label = el.textContent;
      el.classList.add("armed");
      el.textContent = "Tasdiqlaysizmi?";
      haptic("warning");
      setTimeout(() => { el.classList.remove("armed"); el.textContent = label; }, 3000);
      return;
    }
    el.disabled = true;
    try {
      await REMOTE[act](el);
      await refresh();
    } catch (err) {
      toast(err.message, false);
    } finally {
      el.disabled = false;
    }
  }

  const SUBMIT = {
    async try(form, fd) {
      const question = String(fd.get("text")).trim();
      lastTry = { ...(await api("POST", "/account/try", { text: question })), question };
    },
    async promo(form, fd) { await api("POST", "/account/promo", { code: String(fd.get("code")).trim() }); },
    async agent(form, fd) { await api("POST", "/agent", { text: String(fd.get("text")).trim() }); },
    async reply(form, fd) {
      const text = String(fd.get("text")).trim();
      const result = await api("POST", `/questions/${form.dataset.id}/reply`, { text, learn: fd.has("learn") });
      toast(fd.has("learn") && !result.learned ? "Yuborildi, lekin bilim bazasi to'lgani uchun eslab qolinmadi" : "Javob yuborildi");
      await sendOff(form, text);
    },
    async draft(form, fd) { await api("POST", `/drafts/${form.dataset.id}/text`, { text: fd.get("text") }); },
    async note(form, fd) { await api("POST", `/customers/${form.dataset.id}/note`, { note: fd.get("note") }); },
    async gap(form, fd) { await api("POST", "/gaps/answer", { question: form.dataset.id, answer: fd.get("answer") }); },
    async kb(form, fd) { await api("POST", "/kb", { info: fd.get("info") }); },
    async quick(form, fd) { await api("POST", "/quick", { key: fd.get("key"), answer: fd.get("answer") }); },
    async schedule(form, fd) {
      await api("POST", "/schedule", { work_start: fd.get("work_start"), work_end: fd.get("work_end"), reply_when: fd.get("reply_when") });
    },
    async settings(form, fd) {
      await api("POST", `/groups/${form.dataset.id}/settings`, {
        swear: fd.has("swear"), links: fd.has("links"), flood: fd.has("flood"), clean: fd.has("clean"), mode: fd.get("mode"),
      });
      await api("POST", `/groups/${form.dataset.id}/profile`, { key: fd.get("profile") || "" });
    },
    async profile(form, fd) { await api("POST", "/profile", { key: fd.get("key") }); },
    async greet(form, fd) { await api("POST", "/greeting", { on: fd.get("on") === "1" }); },
    async night(form, fd) { await api("POST", `/groups/${form.dataset.id}/night`, { start: fd.get("start"), end: fd.get("end") }); },
    async post(form, fd) { await api("POST", `/groups/${form.dataset.id}/post`, { time: fd.get("time"), text: fd.get("text") }); },
  };

  async function onSubmit(e) {
    const form = e.target.closest("form[data-form]");
    if (!form) return;
    e.preventDefault();
    const kind = form.dataset.form;
    const submit = form.querySelector('[type="submit"]');
    if (submit.disabled) return;
    submit.disabled = true;
    try {
      await SUBMIT[kind](form, new FormData(form));
      forget(`${kind}:${form.dataset.id || ""}:`);
      if (kind !== "reply" && kind !== "try") toast(kind === "agent" ? "Yuborildi. Javob botdagi chatga keladi" : kind === "promo" ? "Promokod faollashtirildi" : "Saqlandi");
      await refresh();
    } catch (err) {
      toast(err.message, false);
    } finally {
      submit.disabled = false;
    }
  }

  function onInput(e) {
    const t = e.target;
    if (t.id === "search") {
      const q = t.value.toLowerCase();
      view.querySelectorAll("[data-search]").forEach((card) => {
        const text = card.textContent + (card.querySelector("textarea")?.value || "");
        card.hidden = !text.toLowerCase().includes(q);
      });
      return;
    }
    if (!t.form || t.type === "checkbox") return;
    unsaved.set(keyOf(t), t.value);
    if (t.tagName !== "TEXTAREA") return;
    grow(t);
    if (t.name === "info") updateInfo(t);
  }

  for (const root of [view, sheet]) {
    root.addEventListener("click", onClick);
    root.addEventListener("submit", onSubmit);
    root.addEventListener("input", onInput);
  }

  // Bosilgan joydan to'lqin tarqaladi
  document.addEventListener("pointerdown", (e) => {
    const el = e.target.closest(".btn, .pill, .item");
    if (!el || el.disabled || calm()) return;
    const box = el.getBoundingClientRect();
    const size = Math.max(box.width, box.height) * 2;
    const wave = document.createElement("span");
    wave.className = "ripple";
    wave.style.width = wave.style.height = `${size}px`;
    wave.style.left = `${e.clientX - box.left - size / 2}px`;
    wave.style.top = `${e.clientY - box.top - size / 2}px`;
    el.append(wave);
    setTimeout(() => wave.remove(), 650);
  });

  tabs.addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-tab]");
    if (!btn) return;
    haptic("tap");
    if (btn.dataset.tab === current) view.scrollTo({ top: 0, behavior: "smooth" });
    else show(btn.dataset.tab);
  });

  const goBack = () => (window.StoryGame.isOpen() ? window.StoryGame.close() : openChat ? closeSheet() : show("more"));
  $("back").addEventListener("click", goBack);
  if (tg && tg.BackButton) tg.BackButton.onClick(goBack);
  backdrop.addEventListener("click", closeSheet);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && openChat) closeSheet(); });

  $("refresh").addEventListener("click", (e) => {
    const btn = e.currentTarget;
    btn.classList.remove("spin");
    void btn.offsetWidth;
    btn.classList.add("spin");
    refresh();
  });

  // Chapga yoki o'ngga surib bo'lim almashtirish
  let from = null;
  view.addEventListener("touchstart", (e) => {
    from = e.target.closest("input, textarea, select, .scroller") ? null : e.touches[0];
  }, { passive: true });
  view.addEventListener("touchend", (e) => {
    if (!from || isSub(current)) return;
    const dx = e.changedTouches[0].clientX - from.clientX;
    const dy = e.changedTouches[0].clientY - from.clientY;
    const next = order[order.indexOf(current) + (dx < 0 ? 1 : -1)];
    if (next && Math.abs(dx) > 70 && Math.abs(dx) > Math.abs(dy) * 2) {
      haptic("tap");
      show(next);
    }
  }, { passive: true });

  // Yorug' va qorong'i mavzu: tanlanmagan bo'lsa Telegram mavzusiga ergashadi
  function setTheme(theme, remember) {
    document.documentElement.dataset.theme = theme;
    const bg = getComputedStyle(document.documentElement).getPropertyValue("--bg").trim();
    try {
      tg?.setHeaderColor?.(bg);
      tg?.setBackgroundColor?.(bg);
    } catch (_) { /* eski Telegram versiyalari */ }
    if (remember) try { localStorage.setItem("theme", theme); } catch (_) { /* saqlanmasa ham ishlaydi */ }
  }
  // Rang palitrasi (zumrad, binafsha, quyosh, okean, yoqut, kumush)
  const PALETTE_IDS = ["emerald", "violet", "sunset", "ocean", "ruby", "midnight"];
  function setPalette(id, remember) {
    const next = PALETTE_IDS.includes(id) ? id : "emerald";
    document.documentElement.dataset.palette = next;
    document.querySelectorAll(".swatch").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.palette === next)));
    if (remember) try { localStorage.setItem("palette", next); } catch (_) { /* saqlanmasa ham ishlaydi */ }
    const bg = getComputedStyle(document.documentElement).getPropertyValue("--bg").trim();
    try { tg?.setHeaderColor?.(bg); tg?.setBackgroundColor?.(bg); } catch (_) { /* eski Telegram versiyalari */ }
  }
  let savedPalette = null;
  try { savedPalette = localStorage.getItem("palette"); } catch (_) { savedPalette = null; }
  setPalette(savedPalette, false);

  // Shisha effekti: yorug'lik nuqtasi barmoq turgan joyga ergashadi
  const GLASS = ".btn, .card, .tiles button, .item";
  const aim = (e) => {
    const el = e.target.closest?.(GLASS);
    if (!el) return;
    const r = el.getBoundingClientRect();
    el.style.setProperty("--mx", `${((e.clientX - r.left) / r.width) * 100}%`);
    el.style.setProperty("--my", `${((e.clientY - r.top) / r.height) * 100}%`);
  };
  document.addEventListener("pointerdown", aim, { passive: true });

  let saved = null;
  try { saved = localStorage.getItem("theme"); } catch (_) { saved = null; }
  setTheme(saved === "light" || saved === "dark" ? saved : "dark");
  $("theme").addEventListener("click", () => {
    haptic("tap");
    const flip = () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark", true);
    if (document.startViewTransition && !calm()) document.startViewTransition(flip);
    else flip();
  });

  // Yangi xabarlarni 20 soniyada bir tekshiradi; yozayotganingizda ekranga tegmaydi
  setInterval(async () => {
    if (!initData || document.hidden || window.StoryGame.isOpen()) return;
    try {
      const data = await api("GET", "/inbox");
      const ids = [...data.drafts, ...data.questions].map((x) => x.id);
      badge(ids.length);
      if (inboxIds === null) { inboxIds = ids; return; }
      const fresh = ids.some((id) => !inboxIds.includes(id));
      if (ids.join() === inboxIds.join()) return;
      const busy = openChat || view.querySelector(".armed") || view.querySelector("#search")?.value
        || document.activeElement.matches("input, textarea, select");
      if (fresh) toast("Yangi xabar keldi");
      inboxIds = ids;
      if (!busy && (current === "inbox" || current === "home")) await show(current, true);
    } catch (_) { /* keyingi urinishda */ }
  }, 20000);

  show("home");
})();
