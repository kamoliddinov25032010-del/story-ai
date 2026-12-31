/* Yangi yil bezaklari: qor, girlyanda, archalar, sanoq va salyut.
   Faqat 1-dekabrdan 14-yanvargacha ishlaydi; 🎄 tugmasi bilan o'chirib qo'yish mumkin. */
(() => {
  "use strict";

  const today = new Date();
  const season = today.getMonth() === 11 || (today.getMonth() === 0 && today.getDate() <= 14);
  const year = today.getMonth() === 11 ? today.getFullYear() + 1 : today.getFullYear();
  const midnight = new Date(year, 0, 1).getTime();
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const rand = (a, b) => a + Math.random() * (b - a);
  const COLORS = ["#ff5d73", "#ffd166", "#5cf7c4", "#6fb7ff", "#d59bff"];

  let enabled = season;
  try { if (season && localStorage.getItem("newyear") === "off") enabled = false; } catch (_) { /* saqlanmasa ham ishlaydi */ }

  // ------------------------------------------------------------ archa
  /** Bitta archa: uch qavat, qor, o'yinchoqlar, chiroqlar va yulduz. */
  function tree(cls = "", decorated = true) {
    const balls = [[50, 34], [40, 52], [62, 55], [33, 76], [52, 72], [70, 80], [24, 101], [45, 97], [63, 104], [78, 100]];
    return `<svg class="ny-tree ${cls}" viewBox="0 0 100 132" aria-hidden="true">
      <rect x="43" y="108" width="14" height="20" rx="3" fill="#7a4a26"/>
      <path d="M50 46L90 112Q70 104 50 114Q30 104 10 112Z" fill="#0b6b47"/>
      <path d="M50 30L81 84Q65 77 50 87Q35 77 19 84Z" fill="#108a5a"/>
      <path d="M50 12L71 55Q60 50 50 59Q40 50 29 55Z" fill="#17a56c"/>
      <path d="M50 12L59 30Q54 27 50 32Q46 27 41 30Z" fill="#f2fffa"/>
      ${decorated ? `
      <path class="ny-tinsel" d="M38 48Q52 58 64 46M28 74Q50 90 73 68M17 103Q48 122 83 94" fill="none" stroke="#ffd166" stroke-width="1.6" stroke-linecap="round"/>
      ${balls.map(([x, y], i) => `<circle class="ny-ball" cx="${x}" cy="${y}" r="3.6" fill="${COLORS[i % COLORS.length]}" style="--d:${(i % 5) * 0.34}s"/>`).join("")}
      <path class="ny-star" d="M50 1l3.3 7 7.7 1-5.600 5.300 1.400 7.600-6.800-3.700-6.800 3.700 1.400-7.600-5.600-5.300 7.700-1z" fill="#ffd166"/>` : ""}
    </svg>`;
  }

  const gift = (cls, box, ribbon) => `<svg class="ny-gift ${cls}" viewBox="0 0 40 40" aria-hidden="true">
    <rect x="5" y="16" width="30" height="21" rx="3" fill="${box}"/><rect x="3" y="11" width="34" height="8" rx="2" fill="${box}"/>
    <path d="M20 11v26" stroke="${ribbon}" stroke-width="5"/>
    <path d="M20 11C8 12 8 0 20 9C32 0 32 12 20 11Z" fill="${ribbon}"/></svg>`;

  const snowman = `<svg class="ny-snowman" viewBox="0 0 60 80" aria-hidden="true">
    <circle cx="30" cy="59" r="19" fill="#f4fbff"/><circle cx="30" cy="30" r="13" fill="#fff"/>
    <rect x="21" y="8" width="18" height="12" rx="2" fill="#c22f3d"/><rect x="17" y="18" width="26" height="4" rx="2" fill="#c22f3d"/>
    <circle cx="25" cy="28" r="1.800" fill="#12211c"/><circle cx="35" cy="28" r="1.800" fill="#12211c"/>
    <path d="M30 32l11 3-11 2z" fill="#ff8a3d"/><path d="M18 41q12 7 24 0l1 5q-13 7-26 0z" fill="#2fbf87"/>
    <circle cx="30" cy="54" r="2" fill="#12211c"/><circle cx="30" cy="63" r="2" fill="#12211c"/>
    <path class="ny-arm" d="M46 52l12-12m-5 5l6 0" stroke="#7a4a26" stroke-width="2.500" fill="none" stroke-linecap="round"/></svg>`;

  // ------------------------------------------------------------ sanoq
  function remaining() {
    const left = Math.max(0, Math.floor((midnight - Date.now()) / 1000));
    return [["kun", Math.floor(left / 86400)], ["soat", Math.floor(left / 3600) % 24], ["daqiqa", Math.floor(left / 60) % 60], ["soniya", left % 60]];
  }
  const arrived = () => Date.now() >= midnight;
  const countHtml = () => remaining().map(([unit, n]) => `<span><b>${String(n).padStart(2, "0")}</b>${unit}</span>`).join("");

  /** Bosh sahifadagi bayram kartasi. Mavsumdan tashqarida bo'sh qaytadi. */
  function banner() {
    if (!enabled) return "";
    const done = arrived();
    return `<section class="ny-banner" data-ny="party" role="button" tabindex="0" aria-label="Salyut otish">
      <h2>${done ? `Yangi ${year}-yil muborak!` : `${year}-yilgacha`}</h2>
      ${done ? "<p>Savdongiz barakali, mijozlaringiz ko'p bo'lsin!</p>" : `<div class="ny-count" data-ny-count>${countHtml()}</div>`}
      <div class="ny-forest">
        ${tree("s2")}${snowman}${tree("s3")}${tree("s5")}${gift("g1", "#c22f3d", "#ffd166")}${gift("g2", "#2f7fd6", "#fff")}${tree("s4")}${tree("s1")}
      </div>
      <p class="ny-tip">Archani bosing 🎆</p>
    </section>`;
  }

  // ------------------------------------------------------------ salyut
  let sparks = [], canvasFx = null, fxFrame = 0;

  function burst(x, y, count = 46) {
    if (!enabled || calm.matches) return;
    if (!canvasFx) {
      canvasFx = document.createElement("canvas");
      canvasFx.className = "ny-fx";
      canvasFx.width = innerWidth; canvasFx.height = innerHeight;
      document.body.append(canvasFx);
    }
    const color = COLORS[Math.floor(Math.random() * COLORS.length)];
    for (let i = 0; i < count; i++) {
      const a = (i / count) * Math.PI * 2, v = rand(60, 230);
      sparks.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v - 40, life: rand(0.7, 1.3), color: i % 3 ? color : "#fff" });
    }
    if (fxFrame) return;
    const ctx = canvasFx.getContext("2d");
    let last = performance.now();
    const step = (now) => {
      const dt = Math.max(0, Math.min(0.05, (now - last) / 1000));
      last = now;
      ctx.clearRect(0, 0, canvasFx.width, canvasFx.height);
      for (const s of sparks) {
        s.life -= dt; s.vy += 150 * dt; s.vx *= 0.98; s.x += s.vx * dt; s.y += s.vy * dt;
        ctx.globalAlpha = Math.max(0, Math.min(1, s.life));
        ctx.fillStyle = s.color;
        ctx.beginPath(); ctx.arc(s.x, s.y, 2.4, 0, Math.PI * 2); ctx.fill();
      }
      sparks = sparks.filter((s) => s.life > 0);
      if (sparks.length) { fxFrame = requestAnimationFrame(step); return; }
      canvasFx.remove(); canvasFx = null; fxFrame = 0;
    };
    fxFrame = requestAnimationFrame(step);
  }

  function show() {
    for (let i = 0; i < 5; i++) {
      setTimeout(() => burst(rand(innerWidth * 0.15, innerWidth * 0.85), rand(innerHeight * 0.12, innerHeight * 0.5)), i * 260);
    }
  }

  // ------------------------------------------------------------ qor
  let snow = null, snowFrame = 0;

  function startSnow() {
    if (calm.matches) return;
    snow = document.createElement("canvas");
    snow.className = "ny-snow";
    document.body.append(snow);
    const ctx = snow.getContext("2d");
    const flakes = [...Array(70)].map(() => ({ x: Math.random(), y: Math.random(), r: rand(0.8, 3), v: rand(0.03, 0.09), p: rand(0, 6) }));
    let last = performance.now();
    const step = (now) => {
      const dt = Math.max(0, Math.min(0.05, (now - last) / 1000));
      last = now;
      if (document.hidden) { snowFrame = 0; return; } // ilova fonda bo'lsa protsessor dam oladi
      snowFrame = requestAnimationFrame(step);
      if (window.StoryGame?.isOpen()) return;
      if (snow.width !== innerWidth || snow.height !== innerHeight) { snow.width = innerWidth; snow.height = innerHeight; }
      ctx.clearRect(0, 0, snow.width, snow.height);
      ctx.fillStyle = document.documentElement.dataset.theme === "light" ? "#7fb4d9" : "#fff";
      for (const f of flakes) {
        f.y += f.v * dt; f.p += dt;
        if (f.y > 1.02) { f.y = -0.02; f.x = Math.random(); }
        ctx.globalAlpha = 0.25 + f.r / 5;
        ctx.beginPath(); ctx.arc(f.x * snow.width + Math.sin(f.p) * 12, f.y * snow.height, f.r, 0, Math.PI * 2); ctx.fill();
      }
    };
    snowFrame = requestAnimationFrame(step);
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden && snow && !snowFrame) { last = performance.now(); snowFrame = requestAnimationFrame(step); }
    });
  }

  // ------------------------------------------------------------ bezaklarni qo'yish va olib tashlash
  function mount() {
    document.body.classList.add("ny");
    const garland = document.createElement("div");
    garland.className = "ny-garland";
    garland.setAttribute("aria-hidden", "true");
    garland.innerHTML = [...Array(14)].map((_, i) => `<i style="--c:${COLORS[i % COLORS.length]};--d:${(i % 4) * 0.35}s;--y:${i % 2 ? 7 : 2}px"></i>`).join("");
    const woods = document.createElement("div");
    woods.className = "ny-woods";
    woods.setAttribute("aria-hidden", "true");
    woods.innerHTML = ["w1", "w2", "w3", "w4", "w5", "w6"].map((c, i) => tree(c, i % 2 === 0)).join("");
    const santa = document.createElement("div");
    santa.className = "ny-santa";
    santa.setAttribute("aria-hidden", "true");
    santa.textContent = "🦌🦌🛷🎅✨";
    document.body.append(garland, woods, santa);
    startSnow();
  }

  function unmount() {
    document.body.classList.remove("ny");
    document.querySelectorAll(".ny-garland, .ny-woods, .ny-santa, .ny-snow, .ny-banner").forEach((el) => el.remove());
    cancelAnimationFrame(snowFrame);
    snow = null;
  }

  if (season) {
    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "icon-btn ny-toggle";
    toggle.textContent = "🎄";
    toggle.setAttribute("aria-label", "Yangi yil bezaklari");
    toggle.setAttribute("aria-pressed", String(enabled));
    document.getElementById("theme").before(toggle);
    toggle.addEventListener("click", () => {
      enabled = !enabled;
      toggle.setAttribute("aria-pressed", String(enabled));
      try { localStorage.setItem("newyear", enabled ? "on" : "off"); } catch (_) { /* saqlanmasa ham ishlaydi */ }
      if (enabled) { mount(); show(); } else unmount();
      document.getElementById("refresh").click(); // bayram kartasi paydo bo'lsin yoki yo'qolsin
    });
    if (enabled) mount();

    const party = (e) => {
      if (!e.target.closest('[data-ny="party"]')) return;
      if (e.type === "keydown" && e.key !== "Enter" && e.key !== " ") return;
      e.preventDefault();
      show();
    };
    document.addEventListener("click", party);
    document.addEventListener("keydown", party);

    let celebrated = arrived();
    setInterval(() => {
      if (!enabled || document.hidden) return;
      const box = document.querySelector("[data-ny-count]");
      if (box) box.innerHTML = countHtml();
      if (!celebrated && arrived()) {
        celebrated = true;
        show();
        document.getElementById("refresh").click();
      }
    }, 1000);
  }

  window.NewYear = { banner, burst, active: () => enabled };
})();
