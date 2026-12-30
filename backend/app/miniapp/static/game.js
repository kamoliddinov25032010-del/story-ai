/* "Savol ovchisi": customer questions fall as chat bubbles, you shoot replies at them.
   window.StoryGame.open({ best, haptic, onEnd(score) -> Promise<{best, rank, players}>, onClose }) */
(() => {
  "use strict";

  const WORDS = ["Narxi?", "Manzil?", "Ochiqmi?", "Dostavka?", "Bormi?", "Qachon?", "Chegirma?", "Qancha?", "Salom!", "Ish vaqti?"];
  const POWERS = { triple: ["AI", "#f59e0b"], shield: ["🛡", "#10b981"], bomb: ["💥", "#ef4444"], heart: ["❤", "#ec4899"] };
  const rand = (a, b) => a + Math.random() * (b - a);
  const pick = (list) => list[Math.floor(Math.random() * list.length)];

  let ui = null; // the open game, so it can be closed from outside

  function open(options) {
    close();
    const root = document.createElement("div");
    root.className = "game";
    root.innerHTML = `
      <canvas aria-label="O'yin maydoni"></canvas>
      <div class="game-hud">
        <button type="button" class="game-btn" data-g="exit" aria-label="Yopish">✕</button>
        <div class="game-score"><b data-g="score">0</b><small data-g="level">1-bosqich</small></div>
        <span class="game-lives" data-g="lives"></span>
        <button type="button" class="game-btn" data-g="sound" aria-label="Ovoz">🔊</button>
        <button type="button" class="game-btn" data-g="pause" aria-label="Pauza">⏸</button>
      </div>
      <div class="game-panel" data-g="panel"></div>`;
    document.body.append(root);

    const $ = (name) => root.querySelector(`[data-g="${name}"]`);
    const canvas = root.querySelector("canvas");
    const ctx = canvas.getContext("2d");
    const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let W = 0, H = 0, frame = 0, last = 0, state = "menu", sound = true, audio = null, best = options.best || 0;
    let g = null;

    function resize() {
      const ratio = Math.min(devicePixelRatio || 1, 2);
      W = root.clientWidth; H = root.clientHeight;
      canvas.width = W * ratio; canvas.height = H * ratio;
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
      if (g) { g.x = Math.min(g.x, W - 24); g.target = g.x; }
    }

    function beep(freq, length = 0.07, type = "triangle", volume = 0.05) {
      if (!sound) return;
      try {
        audio = audio || new (window.AudioContext || window.webkitAudioContext)();
        const osc = audio.createOscillator(), gain = audio.createGain();
        osc.type = type; osc.frequency.value = freq;
        gain.gain.setValueAtTime(volume, audio.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, audio.currentTime + length);
        osc.connect(gain).connect(audio.destination);
        osc.start(); osc.stop(audio.currentTime + length);
      } catch (_) { sound = false; }
    }

    function fresh() {
      return {
        x: W / 2, target: W / 2, score: 0, level: 1, kills: 0, lives: 3, combo: 0, answered: 0,
        shots: [], foes: [], bits: [], drops: [], texts: [], stars: [...Array(60)].map(() => ({ x: rand(0, W), y: rand(0, H), s: rand(0.5, 2) })),
        fire: 0, spawn: 0.6, triple: 0, shield: 0, hurt: 0, shake: 0, boss: null, bossDone: 1,
      };
    }

    const shipY = () => H - 70;
    const multiplier = () => Math.min(5, 1 + Math.floor(g.combo / 8));

    function addFoe(kind, x, y) {
      const roll = Math.random();
      kind = kind || (g.level > 2 && roll < 0.18 ? "angry" : g.level > 1 && roll < 0.35 ? "long" : "normal");
      const text = kind === "angry" ? "TEZROQ!" : kind === "long" ? "Batafsil ayting…" : pick(WORDS);
      ctx.font = "600 14px system-ui, sans-serif";
      const w = ctx.measureText(text).width + 28;
      const speed = (44 + g.level * 7) * (kind === "angry" ? 1.7 : kind === "long" ? 0.7 : 1) * rand(0.85, 1.15);
      const hp = kind === "long" ? 3 : 1;
      g.foes.push({ kind, text, w, h: 36, x: x ?? rand(8 + w / 2, W - w / 2 - 8), y: y ?? -30, speed, hp, max: hp, flash: 0 });
    }

    function burst(x, y, color, count = 12) {
      for (let i = 0; i < (calm ? 4 : count); i++) {
        const a = rand(0, Math.PI * 2), v = rand(40, 190);
        g.bits.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, life: rand(0.3, 0.7), color });
      }
    }

    function note(x, y, text, color = "#fff") { g.texts.push({ x, y, text, color, life: 0.8 }); }

    function kill(foe) {
      g.foes.splice(g.foes.indexOf(foe), 1);
      g.combo += 1; g.answered += 1; g.kills += 1;
      const gain = (foe.kind === "normal" ? 10 : 25) * multiplier();
      g.score += gain;
      note(foe.x, foe.y, `+${gain}`, "#99f6d4");
      burst(foe.x, foe.y, foe.kind === "angry" ? "#fb7185" : "#6ee7b7");
      beep(520 + Math.min(g.combo, 30) * 18);
      if (Math.random() < 0.08) {
        const kind = pick(g.lives < 3 ? ["triple", "shield", "bomb", "heart"] : ["triple", "shield", "bomb"]);
        g.drops.push({ kind, x: foe.x, y: foe.y });
      }
      if (g.kills % 14 === 0) levelUp();
    }

    function levelUp() {
      g.level += 1;
      note(W / 2, H / 2, `${g.level}-bosqich!`, "#fde68a");
      beep(660, 0.25, "sine", 0.08);
      options.haptic?.("success");
    }

    function loseLife() {
      if (g.shield > 0) { g.shield = 0; beep(220, 0.2); note(g.x, shipY() - 40, "Qalqon saqladi!", "#6ee7b7"); return; }
      g.lives -= 1; g.combo = 0; g.hurt = 1.2; g.shake = calm ? 0 : 0.35;
      beep(130, 0.35, "sawtooth", 0.09);
      options.haptic?.("error");
      if (g.lives <= 0) finish();
    }

    function collect(drop) {
      const [label, color] = POWERS[drop.kind];
      burst(drop.x, drop.y, color, 18);
      beep(880, 0.18, "sine", 0.08);
      options.haptic?.("success");
      if (drop.kind === "triple") g.triple = 8;
      if (drop.kind === "shield") g.shield = 10;
      if (drop.kind === "heart") g.lives = Math.min(3, g.lives + 1);
      if (drop.kind === "bomb") {
        [...g.foes].forEach(kill);
        if (g.boss) g.boss.hp -= 10;
      }
      note(drop.x, drop.y - 20, drop.kind === "bomb" ? "Hammasiga javob!" : label, color);
    }

    function update(dt) {
      g.x += (g.target - g.x) * Math.min(1, dt * 18);
      for (const key of ["triple", "shield", "hurt", "shake"]) g[key] = Math.max(0, g[key] - dt);

      g.fire -= dt;
      if (g.fire <= 0) {
        g.fire = 0.22;
        const spread = g.triple > 0 ? [-110, 0, 110] : [0];
        for (const vx of spread) g.shots.push({ x: g.x, y: shipY() - 22, vx });
      }

      if (!g.boss && g.level % 3 === 0 && g.bossDone < g.level) {
        const hp = 18 + g.level * 4;
        g.boss = { x: W / 2, y: -60, hp, max: hp, dir: 1, spit: 2, flash: 0 };
        note(W / 2, H / 3, "KATTA BUYURTMA!", "#fbbf24");
      }
      g.spawn -= dt;
      if (g.spawn <= 0) {
        addFoe();
        g.spawn = Math.max(0.42, 1.25 - g.level * 0.08) * (g.boss ? 2.2 : 1);
      }

      const boss = g.boss;
      if (boss) {
        boss.y += (110 - boss.y) * Math.min(1, dt * 1.5);
        boss.x += boss.dir * (60 + g.level * 6) * dt;
        if (boss.x > W - 90 || boss.x < 90) boss.dir = boss.x < W / 2 ? 1 : -1;
        boss.flash = Math.max(0, boss.flash - dt);
        boss.spit -= dt;
        if (boss.spit <= 0) { boss.spit = Math.max(1.1, 2.4 - g.level * 0.1); addFoe("normal", boss.x, boss.y + 30); }
      }

      for (const s of g.shots) { s.y -= 520 * dt; s.x += s.vx * dt; }
      g.shots = g.shots.filter((s) => s.y > -20);
      for (const s of [...g.shots]) {
        const foe = g.foes.find((f) => Math.abs(s.x - f.x) < f.w / 2 && Math.abs(s.y - f.y) < f.h / 2);
        if (foe) {
          g.shots.splice(g.shots.indexOf(s), 1);
          foe.hp -= 1; foe.flash = 0.1;
          if (foe.hp <= 0) kill(foe);
        } else if (g.boss && Math.abs(s.x - g.boss.x) < 80 && Math.abs(s.y - g.boss.y) < 34) {
          g.shots.splice(g.shots.indexOf(s), 1);
          g.boss.hp -= 1; g.boss.flash = 0.08;
          burst(s.x, s.y, "#fbbf24", 3);
        }
      }
      if (g.boss && g.boss.hp <= 0) {
        const gain = 200 * multiplier();
        g.score += gain;
        burst(g.boss.x, g.boss.y, "#fbbf24", 50);
        note(g.boss.x, g.boss.y, `+${gain} Buyurtma yopildi!`, "#fde68a");
        g.bossDone = g.level; g.boss = null; g.shake = calm ? 0 : 0.3;
        levelUp();
      }

      for (const f of [...g.foes]) {
        f.y += f.speed * dt; f.flash = Math.max(0, f.flash - dt);
        const touched = Math.abs(f.x - g.x) < f.w / 2 + 16 && Math.abs(f.y - shipY()) < f.h / 2 + 18;
        if (touched || f.y > H - 26) {
          g.foes.splice(g.foes.indexOf(f), 1);
          burst(f.x, Math.min(f.y, H - 30), "#fb7185");
          loseLife();
          if (state !== "play") return;
        }
      }
      for (const d of [...g.drops]) {
        d.y += 95 * dt;
        if (Math.hypot(d.x - g.x, d.y - shipY()) < 38) { g.drops.splice(g.drops.indexOf(d), 1); collect(d); }
        else if (d.y > H + 20) g.drops.splice(g.drops.indexOf(d), 1);
      }
    }

    function drift(dt) {
      for (const s of g.stars) { s.y += s.s * 22 * dt; if (s.y > H) { s.y = 0; s.x = rand(0, W); } }
      for (const b of g.bits) { b.x += b.vx * dt; b.y += b.vy * dt; b.life -= dt; }
      for (const t of g.texts) { t.y -= 40 * dt; t.life -= dt; }
      g.bits = g.bits.filter((b) => b.life > 0);
      g.texts = g.texts.filter((t) => t.life > 0);
    }

    function bubble(x, y, w, h, fill) {
      const l = x - w / 2, t = y - h / 2, r = Math.min(18, h / 2), tail = 5;
      ctx.beginPath();
      ctx.moveTo(l + r, t);
      ctx.arcTo(l + w, t, l + w, t + h, r);
      ctx.arcTo(l + w, t + h, l, t + h, r);
      ctx.arcTo(l, t + h, l, t, tail);
      ctx.arcTo(l, t, l + w, t, r);
      ctx.closePath();
      ctx.fillStyle = fill;
      ctx.fill();
    }

    function gradient(x, y, size) {
      const fill = ctx.createLinearGradient(x - size, y - size, x + size, y + size);
      fill.addColorStop(0, "#5cf7c4"); fill.addColorStop(0.5, "#1fd79a"); fill.addColorStop(1, "#0f9f7a");
      return fill;
    }

    /** Qishki o'yin: pastda archalar */
    function firs() {
      ctx.fillStyle = "rgba(23,165,108,.35)";
      for (let i = 0, x = 14; x < W; i++, x += 46) {
        const h = 46 + ((i * 37) % 60);
        for (let k = 0; k < 3; k++) {
          const top = H - 26 - h + k * h * 0.22, half = 10 + k * 7;
          ctx.beginPath(); ctx.moveTo(x, top); ctx.lineTo(x + half, top + h * 0.5); ctx.lineTo(x - half, top + h * 0.5); ctx.fill();
        }
      }
    }

    function santaHat(x, y) {
      ctx.fillStyle = "#e11d48";
      ctx.beginPath(); ctx.moveTo(x - 17, y - 14); ctx.quadraticCurveTo(x, y - 48, x + 22, y - 30); ctx.lineTo(x + 15, y - 14); ctx.fill();
      ctx.fillStyle = "#fff";
      ctx.fillRect(x - 19, y - 17, 37, 6);
      ctx.beginPath(); ctx.arc(x + 22, y - 30, 5, 0, Math.PI * 2); ctx.fill();
    }

    function draw() {
      const sky = ctx.createLinearGradient(0, 0, 0, H);
      sky.addColorStop(0, "#030a08"); sky.addColorStop(1, "#0b3a2c");
      ctx.fillStyle = sky;
      ctx.fillRect(0, 0, W, H);
      if (!g) return;
      ctx.save();
      if (g.shake) ctx.translate(rand(-5, 5), rand(-5, 5));
      ctx.fillStyle = "#99f6d4";
      const winter = Boolean(window.NewYear?.active());
      if (winter) ctx.fillStyle = "#fff";
      for (const s of g.stars) {
        ctx.globalAlpha = s.s / 3;
        if (winter) { ctx.beginPath(); ctx.arc(s.x, s.y, s.s * 1.3, 0, Math.PI * 2); ctx.fill(); }
        else ctx.fillRect(s.x, s.y, s.s, s.s);
      }
      ctx.globalAlpha = 1;
      if (winter) firs();
      ctx.fillStyle = "rgba(251,113,133,.45)";
      ctx.fillRect(0, H - 26, W, 2);
      ctx.textAlign = "center"; ctx.textBaseline = "middle";

      for (const s of g.shots) {
        ctx.fillStyle = g.triple > 0 ? "#fbbf24" : "#99f6d4";
        ctx.beginPath(); ctx.moveTo(s.x, s.y - 9); ctx.lineTo(s.x + 5, s.y + 6); ctx.lineTo(s.x, s.y + 2); ctx.lineTo(s.x - 5, s.y + 6); ctx.fill();
      }
      ctx.font = "600 14px system-ui, sans-serif";
      for (const f of g.foes) {
        bubble(f.x, f.y, f.w, f.h, f.flash ? "#fff" : f.kind === "angry" ? "#e11d48" : f.kind === "long" ? "#0f766e" : "#e6fff5");
        ctx.fillStyle = f.kind === "normal" ? "#06251c" : "#fff";
        ctx.fillText(f.text, f.x, f.y);
        if (f.max > 1) for (let i = 0; i < f.hp; i++) { ctx.fillStyle = "#99f6d4"; ctx.fillRect(f.x - 14 + i * 10, f.y + 22, 8, 3); }
      }
      if (g.boss) {
        const b = g.boss;
        bubble(b.x, b.y, 164, 66, b.flash ? "#fff" : "#f59e0b");
        ctx.fillStyle = "#06251c"; ctx.font = "800 15px system-ui, sans-serif";
        ctx.fillText("KATTA BUYURTMA", b.x, b.y - 7);
        ctx.fillStyle = "rgba(27,22,64,.3)"; ctx.fillRect(b.x - 62, b.y + 12, 124, 6);
        ctx.fillStyle = "#06251c"; ctx.fillRect(b.x - 62, b.y + 12, 124 * Math.max(0, b.hp / b.max), 6);
      }
      for (const d of g.drops) {
        const [label, color] = POWERS[d.kind];
        ctx.fillStyle = color; ctx.beginPath(); ctx.arc(d.x, d.y, 17, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = "#fff"; ctx.font = "800 14px system-ui, sans-serif"; ctx.fillText(label, d.x, d.y + 1);
      }

      if (!g.hurt || Math.floor(g.hurt * 10) % 2) {
        const y = shipY();
        ctx.shadowColor = "rgba(150,130,255,.8)"; ctx.shadowBlur = 18;
        ctx.fillStyle = gradient(g.x, y, 22);
        ctx.beginPath(); ctx.arc(g.x, y, 22, 0, Math.PI * 2); ctx.fill();
        ctx.shadowBlur = 0;
        ctx.fillStyle = "#fff";
        ctx.beginPath(); ctx.moveTo(g.x, y - 12); ctx.lineTo(g.x + 10, y + 9); ctx.lineTo(g.x, y + 4); ctx.lineTo(g.x - 10, y + 9); ctx.fill();
        if (window.NewYear?.active()) santaHat(g.x, y);
        if (g.shield > 0) { ctx.strokeStyle = "#6ee7b7"; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(g.x, y, 31, 0, Math.PI * 2); ctx.stroke(); }
      }
      for (const b of g.bits) { ctx.globalAlpha = Math.min(1, b.life * 2); ctx.fillStyle = b.color; ctx.fillRect(b.x, b.y, 4, 4); }
      ctx.font = "800 16px system-ui, sans-serif";
      for (const t of g.texts) { ctx.globalAlpha = Math.min(1, t.life * 2); ctx.fillStyle = t.color; ctx.fillText(t.text, Math.max(80, Math.min(W - 80, t.x)), t.y); }
      ctx.globalAlpha = 1;
      if (multiplier() > 1) { ctx.fillStyle = "#fde68a"; ctx.fillText(`Combo ×${multiplier()}`, W / 2, 76); }
      ctx.restore();
    }

    function hud() {
      $("score").textContent = g ? g.score : 0;
      $("level").textContent = `${g ? g.level : 1}-bosqich`;
      $("lives").textContent = "❤".repeat(g ? Math.max(0, g.lives) : 3);
    }

    function loop(now) {
      const dt = Math.min(0.05, (now - last) / 1000 || 0);
      last = now;
      if (state === "play") update(dt);
      if (g && state !== "pause") drift(dt);
      draw();
      hud();
      frame = requestAnimationFrame(loop);
    }

    function panel(html) {
      $("panel").innerHTML = html ? `<div class="game-card">${html}</div>` : "";
      $("panel").hidden = !html;
    }

    function menu() {
      state = "menu";
      panel(`<h2>Savol ovchisi</h2>
        <p>Mijoz savollari yog'ilyapti. Ularga javob otib ulguring!</p>
        <ul><li>Barmog'ingizni suring, o'q o'zi otiladi</li><li><b>AI</b> uch tomonga otadi, 🛡 qalqon, 💥 hammasiga javob</li>
        <li>Har 3-bosqichda <b>Katta buyurtma</b> keladi</li></ul>
        <p class="hint">Rekordingiz: ${best}</p>
        <button type="button" class="btn primary wide" data-g="start">▶ Boshlash</button>`);
    }

    function start() {
      g = fresh(); state = "play"; panel("");
      beep(440, 0.15, "sine");
    }

    function pause() {
      if (state !== "play") return;
      state = "pause";
      panel(`<h2>Pauza</h2><button type="button" class="btn primary wide" data-g="resume">Davom etish</button>`);
    }

    function finish() {
      state = "over";
      const score = g.score, record = score > best;
      best = Math.max(best, score);
      panel(`<h2>${record ? "🏆 Yangi rekord!" : "O'yin tugadi"}</h2>
        <p class="game-final">${score}</p>
        <p>${g.answered} ta savolga javob berdingiz · ${g.level}-bosqich</p>
        <p class="hint" data-g="rank"> </p>
        <button type="button" class="btn primary wide" data-g="start">Qayta o'ynash</button>`);
      const round = g;
      Promise.resolve(options.onEnd?.(score)).then((result) => {
        if (result && g === round && state === "over") {
          best = Math.max(best, result.best);
          $("rank").textContent = result.rank ? `Reytingda ${result.rank}-o'rin (${result.players} o'yinchi) · rekord ${result.best}` : "";
        }
      }).catch(() => {});
    }

    const move = (e) => {
      if (state !== "play") return;
      const x = e.clientX - canvas.getBoundingClientRect().left;
      g.target = Math.max(24, Math.min(W - 24, x));
    };
    canvas.addEventListener("pointerdown", move);
    canvas.addEventListener("pointermove", move);
    const key = (e) => {
      if (e.key === "Escape") close();
      if (state !== "play") return;
      if (e.key === "ArrowLeft") g.target = Math.max(24, g.target - 40);
      if (e.key === "ArrowRight") g.target = Math.min(W - 24, g.target + 40);
    };
    const hidden = () => { if (document.hidden) pause(); };
    addEventListener("keydown", key);
    addEventListener("resize", resize);
    document.addEventListener("visibilitychange", hidden);
    root.addEventListener("click", (e) => {
      const act = e.target.closest("[data-g]")?.dataset.g;
      if (act === "exit") close();
      else if (act === "start") start();
      else if (act === "pause") pause();
      else if (act === "resume") { state = "play"; panel(""); }
      else if (act === "sound") { sound = !sound; $("sound").textContent = sound ? "🔊" : "🔇"; }
    });

    resize();
    g = fresh();
    menu();
    frame = requestAnimationFrame(loop);

    ui = () => {
      cancelAnimationFrame(frame);
      removeEventListener("keydown", key);
      removeEventListener("resize", resize);
      document.removeEventListener("visibilitychange", hidden);
      audio?.close?.();
      root.remove();
      options.onClose?.();
    };
  }

  function close() {
    const shut = ui;
    ui = null;
    shut?.();
  }

  window.StoryGame = { open, close, isOpen: () => Boolean(ui) };
})();
