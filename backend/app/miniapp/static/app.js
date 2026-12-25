(() => {
  "use strict";

  const tg = window.Telegram && window.Telegram.WebApp;
  if (tg) {
    tg.ready();
    tg.expand();
  }
  const initData = tg ? tg.initData : "";
  const view = document.getElementById("view");
  const toastEl = document.getElementById("toast");
  const statusEl = document.getElementById("status");

  const MODE_LABELS = { off: "O'chirilgan", draft: "Tasdiqlash", auto: "Avtomatik" };
  const GROUP_MODE_LABELS = { mention: "Faqat tilga olinganda", all: "Har bir xabar", off: "O'chirilgan" };
  const REPLY_LABELS = { "": "Doim", inside: "Ish vaqtida", outside: "Ish vaqtidan tashqarida" };

  const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
  ));

  const empty = (text) => `<div class="empty">${esc(text)}</div>`;

  const check = (name, label, on) => (
    `<label class="check"><input type="checkbox" name="${name}" ${on ? "checked" : ""}><span>${esc(label)}</span></label>`
  );

  const options = (labels, selected) => Object.entries(labels).map(
    ([value, label]) => `<option value="${esc(value)}" ${value === selected ? "selected" : ""}>${esc(label)}</option>`
  ).join("");

  async function api(method, path, body) {
    const res = await fetch("/api" + path, {
      method,
      headers: { "Content-Type": "application/json", Authorization: "tma " + initData },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    let data = {};
    try {
      data = await res.json();
    } catch (_) {
      data = {};
    }
    if (!res.ok) throw new Error(data.error || "Xatolik yuz berdi");
    return data;
  }

  function toast(message, ok = true) {
    toastEl.textContent = message;
    toastEl.className = "toast show " + (ok ? "ok" : "bad");
    haptic(ok ? "success" : "error");
    clearTimeout(toast.timer);
    toast.timer = setTimeout(() => { toastEl.className = "toast"; }, 2000);
  }

  function setStatus(online) {
    statusEl.className = "dot" + (online ? " on" : "");
  }

  const haptic = (type) => {
    const h = tg && tg.HapticFeedback;
    if (!h) return;
    if (type === "tap") h.selectionChanged();
    else h.notificationOccurred(type);
  };
  const unsaved = new Map(); // saqlanmagan matnlar: ekran almashsa ham yo'qolmaydi
  const keyOf = (t) => `${t.form.dataset.form}:${t.form.dataset.id || ""}:${t.name}`;
  const searchBox = '<input type="search" id="search" placeholder="Ism yoki matn bo\'yicha qidirish" aria-label="Qidirish">';

  const TEMPLATES = { Narxlar: "Narxlar:\n- ", Manzil: "Manzil: ", "Ish vaqti": "Ish vaqti: ", "Yetkazib berish": "Yetkazib berish: ", Aloqa: "Aloqa: " };
  let byCount = false;

  // ------------------------------------------------------------ screens
  async function renderInbox() {
    const data = await api("GET", "/inbox");
    const total = data.drafts.length + data.questions.length;
    document.querySelector('[data-tab="inbox"]').dataset.badge = total || "";
    const drafts = data.drafts.map((d, i) => `
      <article class="card rise" style="--i:${i}">
        <div class="card-head">
          <span class="who">${esc(d.who || "Mijoz")}</span>
          <span class="chip warn">Javob loyihasi</span>
        </div>
        ${d.question ? `<p class="quote">${esc(d.question)}</p>` : ""}
        <form data-form="draft" data-id="${esc(d.id)}">
          <textarea name="text" rows="4" maxlength="4000">${esc(d.text)}</textarea>
          <div class="row">
            <button class="btn primary" type="submit">Saqlash</button>
            <button class="btn" type="button" data-act="send" data-id="${esc(d.id)}">Yuborish</button>
            <button class="btn" type="button" data-act="copy">Nusxa olish</button>
            <button class="btn" type="button" data-act="discard" data-id="${esc(d.id)}">Rad etish</button>
          </div>
        </form>
      </article>`).join("");
    const questions = data.questions.map((q, i) => `
      <article class="card rise" style="--i:${i + data.drafts.length}">
        <div class="card-head">
          <span class="who">${esc(q.who || "Mijoz")}</span>
          <span class="chip warn">Javob kutilmoqda</span>
        </div>
        <p class="quote">${esc(q.text)}</p>
        <div class="row">
          <button class="btn" type="button" data-act="dismiss" data-id="${esc(q.id)}">Yopish</button>
        </div>
      </article>`).join("");
    if (!drafts && !questions) return empty("Hozircha kutayotgan xabar yo'q");
    return `
      ${searchBox}
      ${drafts ? `<h2>Javob loyihalari</h2>${drafts}` : ""}
      ${questions ? `<h2>Savollar</h2>${questions}` : ""}
      <p class="hint">Yuborish botdagi ✅ tugmasi orqali amalga oshadi.</p>`;
  }

  // Shablon kalitlari: matn serverdan qo'llanadi, bu yerda faqat tugma nomlari
  const TEMPLATE_KEYS = [
    { key: "1", title: "Kurs" },
    { key: "2", title: "Go'zallik salon" },
    { key: "3", title: "Do'kon" },
    { key: "4", title: "Klinika" },
  ];

  async function renderKb() {
    const data = await api("GET", "/kb");
    return `
      <section class="card rise">
        <h2>Bilim bazasi</h2>
        <p class="hint">Bot javoblari shu matn asosida tuziladi.</p>
        <div class="meter">${meter(data.info)}</div>
        ${data.info ? "" : `
          <p class="hint">Bilim bazasi bo'sh. Tayyor shablonni bir bosishda qo'llang, keyin o'zgartiring.</p>
          <div class="chips">${TEMPLATE_KEYS.map((k) => `<button class="btn" type="button" data-act="apply-tpl" data-key="${k.key}">${esc(k.title)}</button>`).join("")}</div>`}
        <form data-form="kb">
          <div class="chips">${Object.keys(TEMPLATES).map((k) => `<button class="seg" type="button" data-act="tpl" data-tpl="${k}">+ ${k}</button>`).join("")}</div>
          <textarea name="info" rows="12" maxlength="8000">${esc(data.info)}</textarea>
          <div class="row">
            <span class="hint">${(data.info || "").length} / 8000</span>
            <button class="btn primary" type="submit">Saqlash</button>
          </div>
        </form>
      </section>`;
  }

  async function renderStats() {
    const s = await api("GET", "/stats");
    const max = Math.max(1, ...s.days.map((d) => d.count));
    const bars = s.days.length
      ? s.days.map((d, i) => `
          <div class="bar-col" title="${esc(d.day)}: ${esc(d.count)}">
            <div class="bar" style="--h:${Math.round((d.count / max) * 100)}%;--i:${i}"></div>
            <span>${esc(d.day.slice(5))}</span>
          </div>`).join("")
      : empty("Hali ma'lumot yo'q");
    const missMax = Math.max(1, ...s.missed_days.map((d) => d.count));
    const missBars = s.missed_days.length
      ? s.missed_days.map((d, i) => `
          <div class="bar-col" title="${esc(d.day)}: ${esc(d.count)}">
            <div class="bar" style="--h:${Math.round((d.count / missMax) * 100)}%;--i:${i}"></div>
            <span>${esc(d.day.slice(5))}</span>
          </div>`).join("")
      : empty("Javobsiz savol yo'q");
    const modes = ["off", "draft", "auto"].map((m) => (
      `<button class="seg ${s.mode === m ? "on" : ""}" type="button" data-act="mode" data-mode="${m}">${esc(MODE_LABELS[m])}</button>`
    )).join("");
    return `
      <section class="stats">
        <div class="card rise stat" style="--i:0"><b>${esc(s.answered)}</b><span>Jami javob</span></div>
        <div class="card rise stat" style="--i:1"><b>${esc(s.week)}</b><span>Shu hafta</span></div>
        <div class="card rise stat" style="--i:2"><b>${esc(s.pending)}</b><span>Kutilayotgan</span></div>
        <div class="card rise stat" style="--i:3"><b>${esc(s.unanswered)}</b><span>Javobsiz savol</span></div>
        <div class="card rise stat" style="--i:4"><b>${s.rate_week == null ? "—" : esc(s.rate_week) + "%"}</b><span>Javob ulushi (hafta)</span></div>
      </section>
      <section class="card rise" style="--i:5">
        <h2>So'nggi kunlar</h2>
        <div class="chart">${bars}</div>
      </section>
      <section class="card rise" style="--i:6">
        <h2>Javobsiz savollar</h2>
        <div class="chart">${missBars}</div>
      </section>
      <section class="card rise" style="--i:7">
        <h2>Haftalik xulosa</h2>
        <div class="stats digest">
          <div class="stat"><b>${esc(s.digest.answered)}</b><span>Javob</span></div>
          <div class="stat"><b>${esc(s.digest.missed)}</b><span>Javobsiz</span></div>
          <div class="stat"><b>${s.digest.rate == null ? "—" : esc(s.digest.rate) + "%"}</b><span>Ulush</span></div>
          <div class="stat"><b>${esc(s.digest.hours)}</b><span>Soat tejaldi</span></div>
        </div>
        <p class="hint">Har dushanba 09:00 da botdan ham shu xulosa keladi.</p>
      </section>
      <section class="card rise" style="--i:8">
        <h2>Takrorlanuvchi savollar</h2>
        <p class="hint">Bot javob bera olmagan savollar. Javobni yozsangiz, u bilim bazasiga qo'shiladi.</p>
        ${s.gaps.length ? s.gaps.map((g, i) => `
          <form data-form="gap" data-q="${esc(g.question)}" class="note-form">
            <div class="row"><span class="who">${esc(g.question)}</span><span class="chip warn">${esc(g.count)} marta</span></div>
            <textarea name="answer" rows="2" maxlength="1000" placeholder="Javob..." required></textarea>
            <div class="row"><button class="btn primary" type="submit">Bilim bazasiga qo'shish</button></div>
          </form>`).join("") : empty("Takrorlanuvchi savol yo'q")}
      </section>
      <section class="card rise" style="--i:9">
        <h2>Javob rejimi</h2>
        <div class="seg-row">${modes}</div>
      </section>`;
  }

  async function renderSchedule() {
    const s = await api("GET", "/schedule");
    return `
      <section class="card rise">
        <h2>Ish vaqti</h2>
        <p class="hint">Bot shu soatlarda va undan tashqarida qanday javob berishini belgilang.</p>
        <form data-form="schedule">
          <div class="pair">
            <label>Boshlanish<input type="time" name="work_start" value="${esc(s.work_start)}"></label>
            <label>Tugash<input type="time" name="work_end" value="${esc(s.work_end)}"></label>
          </div>
          <label>Qachon javob berish
            <select name="reply_when">${options(REPLY_LABELS, s.reply_when)}</select>
          </label>
          <div class="row">
            <button class="btn" type="button" data-act="clear-schedule">Tozalash</button>
            <button class="btn primary" type="submit">Saqlash</button>
          </div>
        </form>
      </section>`;
  }

  async function renderGroups() {
    const { groups } = await api("GET", "/groups");
    if (!groups.length) return empty("Sizda guruh yo'q. Botni guruhga qo'shing (Premium).");
    return groups.map((g, i) => `
      <article class="card rise" style="--i:${i}">
        <div class="card-head">
          <span class="who">${esc(g.title)}</span>
          <span class="chip">${esc(GROUP_MODE_LABELS[g.mode] || g.mode)}</span>
        </div>
        <form data-form="settings" data-id="${esc(g.chat_id)}">
          <div class="checks">
            ${check("swear", "So'kinish", g.swear)}
            ${check("links", "Havola", g.links)}
            ${check("flood", "Flood", g.flood)}
            ${check("clean", "Xizmat xabarlari", g.clean)}
          </div>
          <label>AI javobi
            <select name="mode">${options(GROUP_MODE_LABELS, g.mode)}</select>
          </label>
          <div class="row">
            <span class="hint">O'chirilgan xabarlar: ${esc(g.deleted)}</span>
            <button class="btn primary" type="submit">Saqlash</button>
          </div>
        </form>
        <form data-form="night" data-id="${esc(g.chat_id)}">
          <div class="pair">
            <label>Tungi rejim, boshlanishi<input type="time" name="start" value="${esc(g.night_start)}"></label>
            <label>Tungi rejim, tugashi<input type="time" name="end" value="${esc(g.night_end)}"></label>
          </div>
          <div class="row"><button class="btn primary" type="submit">Tungi rejimni saqlash</button></div>
        </form>
      </article>`).join("");
  }

  async function renderPost() {
    const { groups } = await api("GET", "/groups");
    if (!groups.length) return empty("Kunlik post uchun avval guruh kerak.");
    return groups.map((g, i) => `
      <article class="card rise" style="--i:${i}">
        <div class="card-head">
          <span class="who">${esc(g.title)}</span>
          <span class="chip">${g.daily_time ? "Har kuni " + esc(g.daily_time) : "Rejalashtirilmagan"}</span>
        </div>
        <form data-form="post" data-id="${esc(g.chat_id)}">
          <label>Vaqt<input type="time" name="time" value="${esc(g.daily_time)}"></label>
          <label>Matn
            <textarea name="text" rows="5" maxlength="2000">${esc(g.daily_text)}</textarea>
          </label>
          <div class="row">
            <button class="btn" type="button" data-act="clear-post" data-id="${esc(g.chat_id)}">O'chirish</button>
            <button class="btn primary" type="submit">Saqlash</button>
          </div>
        </form>
      </article>`).join("");
  }

  async function renderTariffs() {
    const { plans } = await api("GET", "/tariffs");
    return `
      <section class="plans">
        ${plans.map((p, i) => `
          <article class="card plan rise" style="--i:${i}">
            <span class="chip">${esc(p.name)}</span>
            <div class="price">${esc(p.price)}<small> ⭐</small></div>
          </article>`).join("")}
      </section>
      <p class="hint">Tarifni sotib olish botda amalga oshadi: botda /start, so'ng Tariflar.</p>`;
  }

  async function renderCustomers() {
    const { customers } = await api("GET", "/customers");
    if (!customers.length) return empty("Hozircha mijozlar yo'q");
    if (byCount) customers.sort((a, b) => b.messages - a.messages);
    const sortBar = `<div class="chips"><button class="seg" type="button" data-act="sort">${byCount ? "Saralash: xabar soni" : "Saralash: odatiy"}</button><button class="seg" type="button" data-act="copy-list">Ro'yxatni nusxalash</button></div>`;
    return searchBox + sortBar + customers.map((c, i) => `
      <article class="card rise" style="--i:${i}">
        <span class="count">${esc(c.messages)} ta</span>
        <div>
          <span class="who">${esc(c.name || "Noma'lum")}</span>
          ${c.muted ? '<span class="chip">Jim</span>' : ""}
        </div>
        <p class="hint">${esc(c.last)}</p>
        <form data-form="note" data-id="${esc(c.chat_id)}" class="note-form">
          <input name="note" maxlength="500" placeholder="Shaxsiy eslatma (faqat siz ko'rasiz)" value="${esc(c.note || "")}">
          <button class="btn" type="submit">Saqlash</button>
        </form>
      </article>`).join("");
  }

  const NEWS = [
    ["Bilim bazasi o'lchagichi", "Matningizda narx, manzil, ish vaqti, yetkazib berish va aloqa bor-yo'qligini ko'rsatadi.", "kb", "Bazani ochish"],
    ["Kunlik savolda seriya", "Botda ketma-ket to'g'ri javob bergan kunlaringiz 🔥 bilan hisoblanadi. Yangi savollar ham qo'shildi."],
    ["Kurs o'zgarishi", "Botdagi valyuta kursi endi 📈 📉 bilan ko'tarilgan yoki tushganini ko'rsatadi."],
    ["Yangi animatsiyalar", "Saqlaganda uchqunlar, mavzu almashganda doira bo'lib ochilish.", "stats", "Statistikani ko'rish"],
  ];

  async function renderNews() {
    return `<h2>Yangiliklar</h2>` + NEWS.map(([title, text, tab, label], i) => `
      <article class="card rise" style="--i:${i}">
        <span class="who">${esc(title)}</span>
        <p class="hint">${esc(text)}</p>
        ${tab ? `<div class="row"><button class="btn" type="button" data-act="go" data-go="${tab}">${esc(label)}</button></div>` : ""}
      </article>`).join("");
  }

  const TOPICS = { Narxlar: /narx|so'm|\$/i, Manzil: /manzil|ko'cha/i, "Ish vaqti": /ish vaqt|\d{1,2}:\d{2}/i, "Yetkazib berish": /yetkaz|dostavka/i, Aloqa: /aloqa|telefon|\+998/i };

  function meter(text) {
    const value = String(text || "").replace(/[‘’ʻʼ`]/g, "'");
    const found = Object.entries(TOPICS).map(([name, re]) => [name, re.test(value)]);
    const percent = found.filter(([, ok]) => ok).length * 20;
    return `<span class="who">To'liqlik: ${percent}%</span>
      <div class="track"><i style="width:${percent}%"></i></div>
      <div class="chips">${found.map(([name, ok]) => `<span class="chip ${ok ? "got" : "miss"}">${ok ? "✓" : "+"} ${name}</span>`).join("")}</div>`;
  }

  function sparks() {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    for (let n = 0; n < 14; n++) {
      const dot = document.createElement("i");
      const angle = (n / 14) * Math.PI * 2;
      dot.className = "spark";
      dot.style.setProperty("--x", `${Math.cos(angle) * (50 + (n % 3) * 18)}px`);
      dot.style.setProperty("--y", `${Math.sin(angle) * (50 + (n % 3) * 18)}px`);
      document.body.append(dot);
      setTimeout(() => dot.remove(), 700);
    }
  }

  const screens = {
    news: renderNews,
    inbox: renderInbox,
    kb: renderKb,
    stats: renderStats,
    schedule: renderSchedule,
    groups: renderGroups,
    post: renderPost,
    tariffs: renderTariffs,
    customers: renderCustomers,
  };

  // ------------------------------------------------------------ navigation
  let current = "inbox";

  const tabs = document.getElementById("tabs");
  const order = [...tabs.querySelectorAll("button")].map((b) => b.dataset.tab);
  let ticket = 0;

  async function show(name, quiet = false) {
    const dir = Math.sign(order.indexOf(name) - order.indexOf(current));
    const mine = ++ticket;
    const top = view.scrollTop;
    current = name;
    tabs.querySelectorAll("button").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
    tabs.querySelector(".active").scrollIntoView({ inline: "center", block: "nearest", behavior: "smooth" });
    if (!initData && name !== "news") {
      view.innerHTML = empty("Ilovani Telegram ichidan oching.");
      setStatus(false);
      return;
    }
    if (!quiet) view.innerHTML = '<div class="skeleton"></div>'.repeat(3);
    try {
      const html = await screens[name]();
      if (mine !== ticket) return; // boshqa bo'limga o'tib ketilgan
      view.style.setProperty("--dir", dir);
      view.classList.toggle("quiet", quiet);
      view.innerHTML = html;
      const info = view.querySelector('[name="info"]');
      if (info) view.querySelector(".meter").innerHTML = meter(unsaved.get(keyOf(info)) ?? info.value);
      view.querySelectorAll("textarea, input:not([type=checkbox])").forEach((t) => {
        if (t.form && unsaved.has(keyOf(t))) t.value = unsaved.get(keyOf(t));
      });
      view.querySelectorAll("textarea").forEach(grow);
      if (!quiet) countUp();
      setStatus(true);
    } catch (err) {
      if (mine !== ticket) return;
      view.innerHTML = empty(err.message) + '<button class="btn retry" type="button" data-act="retry">Qayta urinish</button>';
      setStatus(false);
    }
    view.scrollTop = quiet ? top : 0;
  }

  function grow(t) {
    t.style.height = "auto";
    t.style.height = Math.min(t.scrollHeight + 2, 360) + "px";
  }

  function countUp() {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    view.querySelectorAll(".stat b").forEach((el) => {
      const end = Number(el.textContent);
      if (!end) return;
      const start = performance.now();
      const step = (now) => {
        const p = Math.max(0, Math.min(1, (now - start) / 700));
        el.textContent = Math.round(end * (1 - (1 - p) ** 3));
        if (p < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    });
  }

  view.addEventListener("input", (e) => {
    const t = e.target;
    if (t.id === "search") {
      const q = t.value.toLowerCase();
      view.querySelectorAll("article.card").forEach((c) => {
        const text = c.textContent + (c.querySelector("textarea")?.value || "");
        c.hidden = !text.toLowerCase().includes(q);
      });
      return;
    }
    if (!t.form || t.type === "checkbox") return;
    unsaved.set(keyOf(t), t.value);
    if (t.tagName !== "TEXTAREA") return;
    grow(t);
    if (t.name === "info") {
      t.form.querySelector(".hint").textContent = `${t.value.length} / 8000`;
      view.querySelector(".meter").innerHTML = meter(t.value);
    }
  });

  // Chapga yoki o'ngga surib bo'lim almashtirish
  let from = null;
  view.addEventListener("touchstart", (e) => {
    from = e.target.closest("input, textarea, select, .chart") ? null : e.touches[0];
  }, { passive: true });
  view.addEventListener("touchend", (e) => {
    if (!from) return;
    const dx = e.changedTouches[0].clientX - from.clientX;
    const dy = e.changedTouches[0].clientY - from.clientY;
    const next = order[order.indexOf(current) + (dx < 0 ? 1 : -1)];
    if (next && Math.abs(dx) > 70 && Math.abs(dx) > Math.abs(dy) * 2) {
      haptic("tap");
      show(next);
    }
  }, { passive: true });

  view.addEventListener("click", (e) => {
    const col = e.target.closest(".bar-col");
    if (col) toast(col.title + " ta javob");
  });
  document.getElementById("refresh").addEventListener("click", (e) => {
    e.currentTarget.classList.remove("spin");
    void e.currentTarget.offsetWidth;
    e.currentTarget.classList.add("spin");
    show(current, true);
  });

  document.getElementById("tabs").addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-tab]");
    if (btn) { haptic("tap"); show(btn.dataset.tab); }
  });

  async function runAction(el) {
    const act = el.dataset.act;
    const id = el.dataset.id;
    if (act === "send") {
      const form = el.closest("form");
      const text = form ? form.querySelector('[name="text"]').value : undefined;
      await api("POST", `/drafts/${id}/send`, text === undefined ? {} : { text });
      toast("Javob yuborildi");
    } else if (act === "discard") {
      await api("POST", `/drafts/${id}/discard`, {});
      toast("Javob loyihasi o'chirildi");
    } else if (act === "dismiss") {
      await api("POST", `/questions/${id}/dismiss`, {});
      toast("Savol yopildi");
    } else if (act === "mode") {
      await api("POST", "/mode", { mode: el.dataset.mode });
      toast("Rejim saqlandi");
    } else if (act === "clear-schedule") {
      await api("POST", "/schedule", { work_start: "", work_end: "", reply_when: "" });
      toast("Ish vaqti tozalandi");
    } else if (act === "clear-post") {
      await api("POST", `/groups/${id}/post`, { time: "", text: "" });
      toast("Kunlik post o'chirildi");
    } else {
      return false;
    }
    return true;
  }

  view.addEventListener("click", async (e) => {
    const el = e.target.closest("[data-act]");
    if (!el) return;
    const act = el.dataset.act;
    if (act === "retry") return void show(current);
    if (act === "go") return void show(el.dataset.go);
    if (act === "sort") { byCount = !byCount; return void show(current, true); }
    if (act === "apply-tpl") {
      try {
        await api("POST", `/templates/${el.dataset.key}`);
        toast("Shablon qo'llandi");
        return void show(current, true);
      } catch (err) {
        return void toast(err.message, false);
      }
    }
    if (act === "tpl") {
      const t = view.querySelector('[name="info"]');
      t.value = (t.value.trim() ? t.value.trimEnd() + "\n\n" : "") + TEMPLATES[el.dataset.tpl];
      t.dispatchEvent(new Event("input", { bubbles: true }));
      t.focus();
      return;
    }
    if (act === "copy-list") {
      const list = [...view.querySelectorAll("article.card:not([hidden]) .who")].map((w) => w.textContent);
      try {
        await navigator.clipboard.writeText(list.join("\n"));
        toast(`${list.length} ta ism nusxalandi`);
      } catch (_) {
        toast("Nusxa olib bo'lmadi", false);
      }
      return;
    }
    if (act === "copy") {
      try {
        await navigator.clipboard.writeText(el.form.elements.text.value);
        toast("Nusxa olindi");
      } catch (_) {
        toast("Nusxa olib bo'lmadi", false);
      }
      return;
    }
    // O'chiruvchi amallar ikki marta bosishni talab qiladi
    if (["discard", "dismiss", "clear-schedule", "clear-post"].includes(act) && !el.classList.contains("armed")) {
      const label = el.textContent;
      el.classList.add("armed");
      el.textContent = "Tasdiqlaysizmi?";
      haptic("warning");
      setTimeout(() => { el.classList.remove("armed"); el.textContent = label; }, 3000);
      return;
    }
    if (el.disabled) return;
    el.disabled = true;
    try {
      if (await runAction(el)) {
        const form = el.closest("form");
        for (const key of unsaved.keys()) {
          if (act === "clear-schedule" && key.startsWith("schedule:")) unsaved.delete(key);
          if (act === "clear-post" && key.startsWith(`post:${el.dataset.id}:`)) unsaved.delete(key);
          if ((act === "discard" || act === "send") && form && key.startsWith(`draft:${el.dataset.id}:`)) unsaved.delete(key);
        }
        if (act === "discard" || act === "dismiss" || act === "send") {
          el.closest(".card").classList.add("leave");
          await new Promise((done) => setTimeout(done, 280));
        }
        show(current, true);
      }
    } catch (err) {
      toast(err.message, false);
    } finally {
      el.disabled = false;
    }
  });

  view.addEventListener("submit", async (e) => {
    const form = e.target.closest("form[data-form]");
    if (!form) return;
    e.preventDefault();
    const kind = form.dataset.form;
    const id = form.dataset.id;
    const fd = new FormData(form);
    const value = (key) => String(fd.get(key) ?? "").trim();
    const submit = form.querySelector('[type="submit"]');
    if (submit.disabled) return;
    submit.disabled = true;
    try {
      if (kind === "note") {
        await api("POST", `/customers/${id}/note`, { note: value("note") });
        toast("Eslatma saqlandi");
      } else if (kind === "draft") {
        await api("POST", `/drafts/${id}/text`, { text: value("text") });
      } else if (kind === "gap") {
        await api("POST", "/gaps/answer", { question: form.dataset.q, answer: value("answer") });
      } else if (kind === "kb") {
        await api("POST", "/kb", { info: value("info") });
      } else if (kind === "schedule") {
        await api("POST", "/schedule", {
          work_start: value("work_start"),
          work_end: value("work_end"),
          reply_when: value("reply_when"),
        });
      } else if (kind === "settings") {
        await api("POST", `/groups/${id}/settings`, {
          swear: fd.has("swear"),
          links: fd.has("links"),
          flood: fd.has("flood"),
          clean: fd.has("clean"),
          mode: value("mode"),
        });
      } else if (kind === "night") {
        await api("POST", `/groups/${id}/night`, { start: value("start"), end: value("end") });
      } else if (kind === "post") {
        await api("POST", `/groups/${id}/post`, { time: value("time"), text: value("text") });
      } else {
        return;
      }
      toast("Saqlandi");
      sparks();
      for (const key of unsaved.keys()) {
        if (key.startsWith(`${kind}:${id || ""}:`)) unsaved.delete(key);
      }
      show(current, true);
    } catch (err) {
      toast(err.message, false);
    } finally {
      submit.disabled = false;
    }
  });

  // Yorug' va qorong'i mavzu
  const themeBtn = document.getElementById("theme");
  function setTheme(light) {
    document.documentElement.classList.toggle("light", light);
    themeBtn.textContent = light ? "☾" : "☀";
    try { localStorage.setItem("theme", light ? "light" : "dark"); } catch (_) { /* saqlanmasa ham ishlaydi */ }
  }
  let saved = null;
  try { saved = localStorage.getItem("theme"); } catch (_) { saved = null; }
  setTheme(saved ? saved === "light" : Boolean(tg && tg.colorScheme === "light"));
  themeBtn.addEventListener("click", () => {
    haptic("tap");
    const flip = () => setTheme(!document.documentElement.classList.contains("light"));
    if (document.startViewTransition) document.startViewTransition(flip);
    else flip();
  });

  // Bosilgan joydan to'lqin
  document.addEventListener("pointerdown", (e) => {
    const btn = e.target.closest(".btn, .seg");
    if (!btn) return;
    const box = btn.getBoundingClientRect();
    const wave = document.createElement("i");
    wave.className = "ripple";
    wave.style.left = `${e.clientX - box.left}px`;
    wave.style.top = `${e.clientY - box.top}px`;
    btn.append(wave);
    setTimeout(() => wave.remove(), 500);
  });

  // Inbox har 20 soniyada o'zi yangilanadi (yozayotganingizda tegmaydi)
  let seen = null;
  setInterval(async () => {
    if (!initData || document.hidden || current !== "inbox") return;
    try {
      const data = await api("GET", "/inbox");
      const ids = [...data.drafts, ...data.questions].map((x) => x.id);
      const fresh = seen && ids.some((id) => !seen.includes(id));
      const changed = seen && ids.join() !== seen.join();
      const busy = view.querySelector(".armed") || view.querySelector("#search")?.value
        || document.activeElement.matches("input, textarea");
      if (changed && busy) return;
      seen = ids;
      if (changed) await show("inbox", true);
      if (fresh) toast("Yangi xabar keldi");
    } catch (_) {
      setStatus(false);
    }
  }, 20000);

  show("inbox");
})();
