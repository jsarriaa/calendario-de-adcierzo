// Calendario: sellos, sobre, hoja de cada puerta, rasca, acertijos, vales y confeti.
(() => {
  "use strict";
  const boot = JSON.parse(document.getElementById("boot").textContent);
  const $ = (id) => document.getElementById(id);
  const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const skew = Date.parse(boot.now) - Date.now(); // reloj del servidor
  const serverNow = () => new Date(Date.now() + skew);
  const theme = document.body.dataset.theme;
  const q = boot.preview ? "?preview=1" : "";
  const state = Object.fromEntries(boot.doors.map((d) => [d.day, d]));
  const fmtDay = new Intl.DateTimeFormat("es-ES", { day: "numeric", month: "long" });
  const fmtShort = new Intl.DateTimeFormat("es-ES", { day: "numeric", month: "short" });

  function el(tag, attrs = {}, ...kids) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === "class") n.className = v;
      else if (k === "text") n.textContent = v;
      else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
      else if (v !== null && v !== undefined && v !== false) n.setAttribute(k, v === true ? "" : v);
    }
    for (const k of kids.flat()) if (k) n.append(k);
    return n;
  }

  // ---------------------------------------------------------------- sellos
  const todayKey = (d) => new Date(d).toLocaleDateString("es-ES", { timeZone: "Europe/Madrid" });

  function paintStamp(day, justOpened = false) {
    const s = state[day];
    const btn = $("d" + day);
    if (!btn || !s) return;
    const at = new Date(s.unlock_at);
    btn.querySelector(".value").textContent = fmtShort.format(at).replace(".", "");
    btn.classList.remove("locked", "ready", "opened", "today", "just-opened");
    btn.querySelector(".postmark")?.remove();
    if (!s.unlocked) {
      btn.classList.add("locked");
      btn.setAttribute("aria-label", `Día ${day}, se abre el ${fmtDay.format(at)}`);
    } else if (s.opened) {
      btn.classList.add("opened");
      if (justOpened) btn.classList.add("just-opened");
      const pm = el("span", { class: "postmark" });
      pm.append(String(at.getDate()), el("br"), fmtShort.format(at).split(" ")[1]?.replace(".", "").toUpperCase() || "");
      btn.querySelector(".face").append(pm);
      btn.setAttribute("aria-label", `Día ${day}, ya abierto`);
    } else {
      btn.classList.add("ready");
      if (!boot.preview && todayKey(at) === todayKey(serverNow())) btn.classList.add("today");
      btn.setAttribute("aria-label", `Día ${day}, listo para abrir`);
    }
  }
  boot.doors.forEach((d) => paintStamp(d.day));

  $("grid").addEventListener("click", (e) => {
    const btn = e.target.closest(".stamp");
    if (!btn) return;
    const day = Number(btn.dataset.day);
    if (!state[day].unlocked) {
      btn.classList.remove("shake");
      void btn.offsetWidth;
      btn.classList.add("shake");
      toast(`Todavía no: se abre el ${fmtDay.format(new Date(state[day].unlock_at))}.`);
      return;
    }
    openDoor(day, btn);
  });

  // ---------------------------------------------------------------- cuenta atrás
  function tick() {
    const box = $("countdown");
    if (!boot.next) {
      box.hidden = boot.preview;
      box.textContent = boot.preview ? "" : "Ya están todas las puertas abiertas.";
      return;
    }
    const ms = Date.parse(boot.next.at) - serverNow().getTime();
    if (ms <= 0) { location.reload(); return; }
    const s = Math.floor(ms / 1000);
    const pad = (n) => String(n).padStart(2, "0");
    const days = Math.floor(s / 86400);
    const clock = `${days ? days + "d " : ""}${pad(Math.floor(s / 3600) % 24)}:${pad(Math.floor(s / 60) % 60)}:${pad(s % 60)}`;
    box.hidden = false;
    box.replaceChildren(el("span", { text: `La puerta ${boot.next.day} se abre en` }), el("span", { class: "clock", text: clock }));
  }
  if (!boot.preview) { tick(); setInterval(tick, 1000); }

  // ---------------------------------------------------------------- sobre
  const seenKey = `adviento-sobre-${boot.id}`;
  const store = {
    get: (k) => { try { return localStorage.getItem(k); } catch { return null; } },
    set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* modo privado */ } },
  };
  function showEnvelope() {
    const scene = $("scene");
    $("envelope").classList.remove("open");
    scene.hidden = false;
    scene.classList.remove("gone");
    $("seal").focus({ focusVisible: false });
  }
  $("seal").addEventListener("click", () => {
    $("envelope").classList.add("open");
    setTimeout(() => $("to-calendar").focus({ preventScroll: true, focusVisible: false }), reduceMotion ? 0 : 1700);
  });
  $("to-calendar").addEventListener("click", () => {
    store.set(seenKey, "1");
    const scene = $("scene");
    scene.classList.add("gone");
    setTimeout(() => { scene.hidden = true; }, 600);
  });
  $("reread").addEventListener("click", showEnvelope);
  if (!boot.preview && !store.get(seenKey)) showEnvelope();

  // ---------------------------------------------------------------- hoja de la puerta
  let lastFocus = null;
  function showSheet() {
    const sheet = $("sheet"), bd = $("backdrop");
    sheet.hidden = bd.hidden = false;
    requestAnimationFrame(() => { sheet.classList.add("show"); bd.classList.add("show"); });
    sheet.focus({ preventScroll: true });
    document.body.style.overflow = "hidden";
  }
  function closeSheet() {
    const sheet = $("sheet"), bd = $("backdrop");
    if (sheet.hidden) return;
    sheet.classList.remove("show"); bd.classList.remove("show");
    sheet.querySelectorAll("audio, video").forEach((m) => m.pause());
    setTimeout(() => { sheet.hidden = bd.hidden = true; $("sheet-content").replaceChildren(); }, 350);
    document.body.style.overflow = "";
    lastFocus?.focus({ preventScroll: true });
  }
  $("close").addEventListener("click", closeSheet);
  $("backdrop").addEventListener("click", closeSheet);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeSheet(); });

  async function api(path, opts = {}) {
    const r = await fetch(`/api/c/${boot.id}/puerta/${path}${q}`, {
      credentials: "same-origin", headers: { "Content-Type": "application/json" }, ...opts,
    });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.error || "No se ha podido abrir. Revisa tu conexión.");
    return data;
  }

  async function openDoor(day, btn) {
    lastFocus = btn;
    let door;
    try { door = await api(day); } catch (err) { toast(err.message); return; }
    $("sheet-content").replaceChildren(...render(door).filter(Boolean));
    showSheet();
    if (!state[day].opened) {
      state[day].opened = !boot.preview;
      if (!boot.preview) paintStamp(day, true);
    }
    if (door.type === "final") setTimeout(() => confetti(), 400);
  }

  function mediaNode(door) {
    if (!door.media) return null;
    if (door.media_kind === "image") {
      const img = el("img", { src: door.media, alt: door.title || `Foto del día ${door.day}` });
      if (door.type === "foto" && door.scratch) return scratchCard(img);
      return img;
    }
    if (door.media_kind === "audio") return el("audio", { src: door.media, controls: true, preload: "metadata" });
    return el("video", { src: door.media, controls: true, playsinline: true, preload: "metadata" });
  }

  function render(door) {
    const at = new Date(state[door.day].unlock_at);
    const out = [el("p", { class: "day-label", text: `Día ${door.day}, ${fmtDay.format(at)}` })];
    const title = el("h2", { id: "sheet-title", text: door.title || "Para ti" });
    const body = door.body ? el("p", { class: "body", text: door.body }) : null;

    switch (door.type) {
      case "vale": {
        const v = el("div", { class: "voucher" },
          el("p", { class: "v-kind", text: "Vale" }), el("h3", { id: "sheet-title", text: door.title || "Vale" }), body);
        const used = (when) => v.append(el("span", { class: "stamp-used", text: `Canjeado el ${fmtShort.format(new Date(when))}` }));
        out.push(v, mediaNode(door));
        if (door.redeemed_at) used(door.redeemed_at);
        else {
          const b = el("button", { class: "btn", type: "button", text: "Canjear este vale" });
          b.addEventListener("click", async () => {
            try { const r = await api(`${door.day}/canjear`, { method: "POST" }); used(r.redeemed_at); b.remove(); confetti(60); }
            catch (err) { toast(err.message); }
          });
          out.push(b);
        }
        return out;
      }
      case "acertijo": {
        out.push(title, body);
        if (door.solved) {
          out.push(el("div", { class: "reward", text: door.reward || "¡Correcto!" }), mediaNode(door));
          return out;
        }
        const input = el("input", { type: "text", "aria-label": "Tu respuesta", autocomplete: "off", placeholder: "Tu respuesta" });
        const msg = el("p", { class: "riddle-msg", "aria-live": "polite" });
        const form = el("form", { class: "riddle-form" }, input, el("button", { class: "btn", type: "submit", text: "Comprobar" }));
        form.addEventListener("submit", async (e) => {
          e.preventDefault();
          try {
            const r = await api(`${door.day}/respuesta`, { method: "POST", body: JSON.stringify({ answer: input.value }) });
            if (r.ok) {
              confetti();
              $("sheet-content").replaceChildren(...render(r.door).filter(Boolean));
            } else {
              form.classList.remove("shake"); void form.offsetWidth; form.classList.add("shake");
              msg.textContent = "Casi. Prueba otra vez.";
              input.select();
            }
          } catch (err) { msg.textContent = err.message; }
        });
        out.push(form, msg);
        if (door.hint) {
          const hb = el("button", { class: "linklike", type: "button", text: "Pedir una pista" });
          hb.addEventListener("click", () => hb.replaceWith(el("p", { class: "riddle-msg", text: `Pista: ${door.hint}` })));
          out.push(hb);
        }
        return out;
      }
      case "cancion": {
        out.push(title, body);
        if (door.embed) {
          const sp = door.embed.includes("spotify");
          out.push(el("iframe", { class: `embed ${sp ? "sp" : "yt"}`, src: door.embed, title: door.title || "Canción",
            allow: "autoplay; clipboard-write; encrypted-media; picture-in-picture; fullscreen", loading: "lazy" }));
        } else if (door.url) {
          out.push(el("a", { class: "btn", href: door.url, target: "_blank", rel: "noopener noreferrer", text: "Escuchar la canción" }));
        }
        out.push(mediaNode(door));
        return out;
      }
      case "final": {
        out.push(title, mediaNode(door), body);
        if (door.gallery?.length) {
          out.push(el("h3", { text: "Todo lo que hemos abierto", style: "font-size:1.3rem;margin:.6rem 0 .7rem" }),
            el("div", { class: "gallery" }, door.gallery.map((g) => el("img", { src: g.src, alt: g.title || `Día ${g.day}`, loading: "lazy" }))));
        }
        return out;
      }
      default:
        out.push(title, mediaNode(door), body);
        if (door.type === "foto" && door.scratch && door.media) out.push(el("p", { class: "scratch-tip", text: "Rasca con el dedo para descubrirla." }));
        return out;
    }
  }

  // ---------------------------------------------------------------- rasca y gana
  function scratchCard(img) {
    const wrap = el("div", { class: "scratch-wrap" }, img);
    const cv = el("canvas", { "aria-label": "Capa para rascar" });
    wrap.append(cv);
    const ctx = cv.getContext("2d", { willReadFrequently: true });
    const accent = getComputedStyle(document.body).getPropertyValue("--accent").trim() || "#b3261e";
    const paint = () => {
      const r = img.getBoundingClientRect();
      const dpr = Math.min(devicePixelRatio || 1, 2);
      cv.width = Math.max(1, r.width * dpr); cv.height = Math.max(1, r.height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.fillStyle = accent; ctx.fillRect(0, 0, r.width, r.height);
      ctx.fillStyle = "rgba(255,255,255,.18)";
      for (let x = -r.height; x < r.width; x += 14) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x + r.height, r.height); ctx.lineTo(x + r.height + 6, r.height); ctx.lineTo(x + 6, 0); ctx.fill(); }
      ctx.fillStyle = "rgba(255,255,255,.95)"; ctx.font = `600 ${Math.max(16, r.width / 14)}px "Instrument Sans", sans-serif`;
      ctx.textAlign = "center"; ctx.fillText("Rasca aquí", r.width / 2, r.height / 2);
      ctx.globalCompositeOperation = "destination-out";
    };
    if (img.complete && img.naturalWidth) requestAnimationFrame(paint); else img.addEventListener("load", paint, { once: true });

    let down = false, last = null, moves = 0;
    const pos = (e) => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    const scratch = (p) => {
      const rad = Math.max(18, cv.getBoundingClientRect().width / 14);
      ctx.lineWidth = rad * 2; ctx.lineCap = "round";
      ctx.beginPath(); ctx.moveTo(...(last || p)); ctx.lineTo(...p); ctx.stroke();
      ctx.beginPath(); ctx.arc(p[0], p[1], rad, 0, Math.PI * 2); ctx.fill();
      last = p;
      if (++moves % 12 === 0) checkDone();
    };
    const checkDone = () => {
      const { data } = ctx.getImageData(0, 0, cv.width, cv.height);
      let clear = 0, total = 0;
      for (let i = 3; i < data.length; i += 4 * 40) { total++; if (data[i] < 40) clear++; }
      if (clear / total > 0.5 && !cv.classList.contains("done")) { cv.classList.add("done"); document.querySelector("#sheet .scratch-tip")?.remove(); confetti(50); }
    };
    cv.addEventListener("pointerdown", (e) => { down = true; last = null; cv.setPointerCapture(e.pointerId); scratch(pos(e)); });
    cv.addEventListener("pointermove", (e) => { if (down) scratch(pos(e)); });
    const up = () => { down = false; last = null; };
    cv.addEventListener("pointerup", up); cv.addEventListener("pointercancel", up);
    cv.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") cv.classList.add("done"); });
    cv.tabIndex = 0;
    return wrap;
  }

  // ---------------------------------------------------------------- avisos
  let toastTimer;
  function toast(text) {
    const t = $("toast");
    t.textContent = text;
    t.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.remove("show"), 2600);
  }

  // ---------------------------------------------------------------- confeti
  function confetti(n = 140) {
    if (reduceMotion) return;
    const cv = $("confetti"), ctx = cv.getContext("2d");
    cv.width = innerWidth; cv.height = innerHeight;
    const css = getComputedStyle(document.body);
    const colors = ["--accent", "--gold", "--paper"].map((v) => css.getPropertyValue(v).trim());
    const bits = Array.from({ length: n }, () => ({
      x: innerWidth / 2 + (Math.random() - .5) * 80, y: innerHeight * .55,
      vx: (Math.random() - .5) * 14, vy: -Math.random() * 15 - 6, r: Math.random() * Math.PI,
      vr: (Math.random() - .5) * .3, w: 6 + Math.random() * 6, h: 4 + Math.random() * 4, c: colors[(Math.random() * 3) | 0],
    }));
    let frames = 0;
    (function step() {
      ctx.clearRect(0, 0, cv.width, cv.height);
      for (const b of bits) {
        b.vy += .45; b.vx *= .99; b.x += b.vx; b.y += b.vy; b.r += b.vr;
        ctx.save(); ctx.translate(b.x, b.y); ctx.rotate(b.r); ctx.fillStyle = b.c; ctx.fillRect(-b.w / 2, -b.h / 2, b.w, b.h); ctx.restore();
      }
      if (++frames < 150) requestAnimationFrame(step); else ctx.clearRect(0, 0, cv.width, cv.height);
    })();
  }

  // ---------------------------------------------------------------- ambiente: nieve, corazones o estrellas
  (function ambient() {
    const cv = $("ambient"), ctx = cv.getContext("2d");
    const color = getComputedStyle(document.body).getPropertyValue("--particle").trim();
    let W, H, parts;
    const count = theme === "noche" ? 70 : theme === "romantico" ? 16 : 45;
    const make = () => ({ x: Math.random() * W, y: Math.random() * H, s: Math.random() * 2 + 1, v: Math.random() * .4 + .2, p: Math.random() * 6.28 });
    const resize = () => { W = cv.width = innerWidth; H = cv.height = innerHeight; parts = Array.from({ length: count }, make); };
    resize(); addEventListener("resize", resize);
    const heart = (x, y, s) => {
      ctx.beginPath(); ctx.moveTo(x, y + s * .3);
      ctx.bezierCurveTo(x, y, x - s, y, x - s, y + s * .4); ctx.bezierCurveTo(x - s, y + s, x, y + s * 1.2, x, y + s * 1.6);
      ctx.bezierCurveTo(x, y + s * 1.2, x + s, y + s, x + s, y + s * .4); ctx.bezierCurveTo(x + s, y, x, y, x, y + s * .3); ctx.fill();
    };
    let t = 0;
    function draw() {
      ctx.clearRect(0, 0, W, H); ctx.fillStyle = color;
      for (const p of parts) {
        if (theme === "noche") {
          ctx.globalAlpha = .25 + .6 * Math.abs(Math.sin(p.p + t * .015 * p.v));
          ctx.fillRect(p.x, p.y, p.s * .8, p.s * .8);
          continue;
        }
        p.y += p.v * (theme === "romantico" ? .6 : 1); p.x += Math.sin(p.p + p.y / 60) * .3;
        if (p.y > H + 10) { p.y = -10; p.x = Math.random() * W; }
        ctx.globalAlpha = theme === "nieve" ? .9 : .5;
        if (theme === "romantico") heart(p.x, p.y, p.s * 2.4);
        else { ctx.beginPath(); ctx.arc(p.x, p.y, p.s, 0, 6.28); ctx.fill(); }
      }
      ctx.globalAlpha = 1; t++;
    }
    if (reduceMotion) { draw(); return; }
    (function loop() { if (!document.hidden) draw(); requestAnimationFrame(loop); })();
  })();

  // Vista previa desde el editor: abrir directamente la puerta pedida
  const m = location.hash.match(/^#d(\d+)$/);
  if (m && state[m[1]]?.unlocked) openDoor(Number(m[1]), $("d" + m[1]));
})();
