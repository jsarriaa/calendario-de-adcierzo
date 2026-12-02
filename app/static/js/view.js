// Calendario: regalos, bienvenida, gestos para abrir, juegos, misiones, álbum y confeti.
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
  const css = (v) => getComputedStyle(document.body).getPropertyValue(v).trim();

  function el(tag, attrs = {}, ...kids) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === "class") n.className = v;
      else if (k === "text") n.textContent = v;
      else if (k.startsWith("on") && typeof v === "function") n.addEventListener(k.slice(2), v);
      else if (v !== null && v !== undefined && v !== false) n.setAttribute(k, v === true ? "" : v);
    }
    for (const k of kids.flat(Infinity)) if (k) n.append(k);
    return n;
  }
  const store = {
    get: (k) => { try { return localStorage.getItem(k); } catch { return null; } },
    set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* modo privado */ } },
  };
  const vibrate = (ms) => { try { navigator.vibrate?.(ms); } catch { /* sin vibración */ } };

  // ---------------------------------------------------------------- regalos
  const todayKey = (d) => new Date(d).toLocaleDateString("es-ES", { timeZone: "Europe/Madrid" });

  function paintGift(day, justOpened = false) {
    const s = state[day];
    const btn = $("d" + day);
    if (!btn || !s) return;
    const at = new Date(s.unlock_at);
    btn.classList.remove("locked", "ready", "opened", "today", "just-opened");
    btn.querySelector(".stk").textContent = s.sticker;
    if (!s.unlocked) {
      btn.classList.add("locked");
      btn.setAttribute("aria-label", `Día ${day}, se abre el ${fmtDay.format(at)}`);
    } else if (s.opened && !s.final) {
      btn.classList.add("opened");
      if (justOpened) btn.classList.add("just-opened");
      btn.setAttribute("aria-label", `Día ${day}, ya abierto`);
    } else {
      btn.classList.add("ready");
      if (!boot.preview && todayKey(at) === todayKey(serverNow())) btn.classList.add("today");
      btn.setAttribute("aria-label", `Día ${day}, ${s.opened ? "ya abierto" : "listo para abrir"}`);
    }
  }
  boot.doors.forEach((d) => paintGift(d.day));

  $("grid").addEventListener("click", (e) => {
    const btn = e.target.closest(".gift");
    if (!btn) return;
    const day = Number(btn.dataset.day);
    if (!state[day].unlocked) {
      btn.classList.remove("shake"); void btn.offsetWidth; btn.classList.add("shake");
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
      box.textContent = boot.preview ? "" : "Ya están todos los regalos disponibles.";
      return;
    }
    const ms = Date.parse(boot.next.at) - serverNow().getTime();
    if (ms <= 0) { location.reload(); return; }
    const s = Math.floor(ms / 1000);
    const pad = (n) => String(n).padStart(2, "0");
    const days = Math.floor(s / 86400);
    const clock = `${days ? days + "d " : ""}${pad(Math.floor(s / 3600) % 24)}:${pad(Math.floor(s / 60) % 60)}:${pad(s % 60)}`;
    box.hidden = false;
    box.replaceChildren(el("span", { text: `El regalo ${boot.next.day} se abre en` }), el("span", { class: "clock", text: clock }));
  }
  if (!boot.preview) { tick(); setInterval(tick, 1000); }

  // ---------------------------------------------------------------- álbum de pegatinas
  function albumCount() {
    const got = boot.doors.filter((d) => d.opened).length;
    $("album-count").textContent = `${got}/${boot.doors.length}`;
    return got;
  }
  albumCount();
  $("album-btn").addEventListener("click", () => {
    lastFocus = $("album-btn");
    const got = albumCount();
    const slots = boot.doors.map((d) => d.opened
      ? el("div", { class: "slot got", title: `Día ${d.day}` }, d.sticker, el("small", { text: String(d.day) }))
      : el("div", { class: "slot", "aria-label": `Día ${d.day}, sin pegatina` }, el("small", { text: String(d.day) })));
    const msg = got === boot.doors.length ? "¡Álbum completo! Lo has abierto todo." :
      got ? `Llevas ${got} de ${boot.doors.length}. Cada regalo que abres te da una pegatina.` :
        "Cada regalo que abras te dará una pegatina. Aún no tienes ninguna.";
    $("sheet-content").replaceChildren(el("p", { class: "day-label", text: "Tu colección" }),
      el("h2", { id: "sheet-title", text: "Mi álbum de pegatinas" }), el("p", { text: msg }), el("div", { class: "album" }, slots));
    showSheet();
  });

  // ---------------------------------------------------------------- bienvenida
  const seenKey = `adviento-bienvenida-${boot.id}`;
  let typingTimer = null;

  function showIntro() {
    const intro = $("intro");
    intro.hidden = false;
    intro.classList.remove("gone");
    $("big-gift").classList.remove("pulled");
    $("bg-string").style.transform = "";
    ["step-photo", "step-letter"].forEach((id) => { if ($(id)) $(id).hidden = true; });
    $("step-gift").hidden = false;
    $("to-calendar").hidden = true;
    $("bg-handle").focus({ preventScroll: true, focusVisible: false });
  }
  function closeIntro() {
    clearInterval(typingTimer);
    store.set(seenKey, "1");
    const intro = $("intro");
    intro.classList.add("gone");
    setTimeout(() => { intro.hidden = true; }, 600);
  }
  function typeLetter() {
    const text = boot.intro || `Te he preparado algo para cada día, ${boot.recipient}. Vuelve cada mañana a abrir un regalo nuevo.`;
    const full = `${text}\n\n${boot.sender}`;
    const out = $("typed");
    out.classList.remove("done");
    let i = 0;
    const finish = () => { clearInterval(typingTimer); out.textContent = full; out.classList.add("done"); $("to-calendar").hidden = false; };
    if (reduceMotion) { finish(); return; }
    out.textContent = "";
    typingTimer = setInterval(() => { out.textContent = full.slice(0, ++i); if (i >= full.length) finish(); }, 38);
    $("step-letter").addEventListener("click", (e) => { if (e.target.id !== "to-calendar") finish(); }, { once: true });
  }
  function afterPull() {
    vibrate(30);
    $("big-gift").classList.add("pulled");
    confetti(90);
    setTimeout(() => {
      $("step-gift").hidden = true;
      if ($("step-photo")) {
        $("step-photo").hidden = false;
        setTimeout(() => { $("step-photo").hidden = true; $("step-letter").hidden = false; typeLetter(); }, reduceMotion ? 0 : 2600);
      } else {
        $("step-letter").hidden = false; typeLetter();
      }
    }, reduceMotion ? 0 : 700);
  }
  // Tirar del lazo: arrastrar hacia abajo (o pulsar con teclado)
  (function pullString() {
    const handle = $("bg-handle"), string = $("bg-string");
    let startY = null, done = false;
    handle.addEventListener("pointerdown", (e) => { startY = e.clientY; handle.setPointerCapture(e.pointerId); });
    handle.addEventListener("pointermove", (e) => {
      if (startY === null || done) return;
      const dy = Math.max(0, e.clientY - startY);
      string.style.transform = `scaleY(${1 + dy / 120})`;
      if (dy > 90) { done = true; afterPull(); }
    });
    const release = () => { if (!done) string.style.transform = ""; startY = null; };
    handle.addEventListener("pointerup", release); handle.addEventListener("pointercancel", release);
    handle.addEventListener("keydown", (e) => { if (!done && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); done = true; afterPull(); } });
    $("reread").addEventListener("click", () => { done = false; showIntro(); });
  })();
  $("skip").addEventListener("click", closeIntro);
  $("to-calendar").addEventListener("click", closeIntro);
  if (!boot.preview && !store.get(seenKey)) showIntro();

  // ---------------------------------------------------------------- hoja
  let lastFocus = null;
  function showSheet() {
    const sheet = $("sheet"), bd = $("backdrop");
    sheet.hidden = bd.hidden = false;
    sheet.scrollTop = 0;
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
  const setContent = (...nodes) => $("sheet-content").replaceChildren(...nodes.flat(Infinity).filter(Boolean));

  async function api(path, opts = {}) {
    const headers = opts.body instanceof FormData ? {} : { "Content-Type": "application/json" };
    const r = await fetch(`/api/c/${boot.id}/puerta/${path}${q}`, { credentials: "same-origin", headers, ...opts });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.error || "No se ha podido abrir. Revisa tu conexión.");
    return data;
  }

  async function openDoor(day, btn) {
    lastFocus = btn;
    let door;
    try { door = await api(day); } catch (err) { toast(err.message); return; }
    const first = !state[day].opened;
    const reveal = () => {
      setContent(render(door, first && !boot.preview));
      if (first) {
        state[day].opened = !boot.preview;
        if (!boot.preview) { paintGift(day, true); albumCount(); $("album-btn").classList.remove("bump"); void $("album-btn").offsetWidth; $("album-btn").classList.add("bump"); }
      }
      if (door.type === "final") setTimeout(() => confetti(), 300);
      $("sheet").scrollTop = 0;
    };
    if ((first || boot.preview) && door.gesture !== "ninguno") {
      setContent(gestureStage(door, () => { vibrate(25); confetti(40); reveal(); }));
    } else {
      reveal();
    }
    showSheet();
  }

  // ---------------------------------------------------------------- gestos para abrir
  function gestureStage(door, onOpen) {
    const at = new Date(state[door.day].unlock_at);
    const head = [el("p", { class: "day-label", text: `Día ${door.day}, ${fmtDay.format(at)}` }),
      el("h2", { id: "sheet-title", text: door.type === "final" ? "El gran final" : "Tienes un regalo" })];
    let opened = false;
    const open = () => { if (!opened) { opened = true; onOpen(); } };
    const keyOpen = (n) => n.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } });
    const g = door.gesture;

    if (g === "deslizar") {
      const knob = el("button", { class: "g-knob", type: "button", "aria-label": "Deslizar para abrir", text: "🎀" });
      const track = el("div", { class: "g-track" }, el("span", { text: "desliza" }), knob);
      let x0 = null;
      knob.addEventListener("pointerdown", (e) => { x0 = e.clientX; knob.setPointerCapture(e.pointerId); });
      knob.addEventListener("pointermove", (e) => {
        if (x0 === null) return;
        const max = track.clientWidth - knob.offsetWidth - 10;
        const dx = Math.min(max, Math.max(0, e.clientX - x0));
        knob.style.transform = `translateX(${dx}px)`;
        if (dx >= max * 0.92) { x0 = null; open(); }
      });
      const back = () => { if (!opened) knob.style.transform = ""; x0 = null; };
      knob.addEventListener("pointerup", back); knob.addEventListener("pointercancel", back);
      keyOpen(knob);
      return el("div", { class: "gesture" }, head, track, el("p", { class: "instr", text: "Desliza para abrir" }));
    }
    if (g === "mantener") {
      const r = 46, circ = 2 * Math.PI * r;
      const ring = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      Object.entries({ cx: 56, cy: 56, r, fill: "none", stroke: css("--accent"), "stroke-width": 6, "stroke-linecap": "round",
        "stroke-dasharray": circ, "stroke-dashoffset": circ }).forEach(([k, v]) => ring.setAttribute(k, v));
      const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("viewBox", "0 0 112 112"); svg.append(ring);
      const bow = el("button", { class: "g-bow", type: "button", "aria-label": "Mantén pulsado para abrir", text: door.sticker });
      let raf = null, t0 = 0;
      const step = (t) => {
        const p = Math.min(1, (t - t0) / 1200);
        ring.setAttribute("stroke-dashoffset", circ * (1 - p));
        if (p >= 1) { raf = null; open(); } else raf = requestAnimationFrame(step);
      };
      bow.addEventListener("pointerdown", (e) => { e.preventDefault(); t0 = performance.now(); raf = requestAnimationFrame(step); vibrate(10); });
      const stop = () => { if (raf) cancelAnimationFrame(raf); raf = null; if (!opened) ring.setAttribute("stroke-dashoffset", circ); };
      bow.addEventListener("pointerup", stop); bow.addEventListener("pointerleave", stop); bow.addEventListener("pointercancel", stop);
      bow.addEventListener("contextmenu", (e) => e.preventDefault());
      keyOpen(bow);
      return el("div", { class: "gesture" }, head, el("div", { class: "g-hold" }, svg, bow), el("p", { class: "instr", text: "Mantén pulsado para abrir" }));
    }
    if (g === "toques") {
      const dots = el("div", { class: "g-dots" }, [0, 1, 2, 3, 4].map(() => el("i")));
      const bow = el("button", { class: "g-bow", type: "button", "aria-label": "Toca 5 veces para romper el lazo", text: "🎀" });
      let n = 0;
      bow.addEventListener("click", () => {
        n++; vibrate(15);
        dots.children[n - 1]?.classList.add("on");
        bow.classList.add("hit"); setTimeout(() => bow.classList.remove("hit"), 120);
        bow.style.rotate = `${(n % 2 ? -1 : 1) * n * 4}deg`;
        if (n >= 5) open();
      });
      return el("div", { class: "gesture" }, head, bow, dots, el("p", { class: "instr", text: "Toca 5 veces para romper el lazo" }));
    }
    // lazo (por defecto): tirar hacia abajo
    const string = el("div", { class: "g-string" });
    const bow = el("button", { class: "g-bow", type: "button", "aria-label": "Tira del lazo para abrir", text: "🎀" });
    let y0 = null;
    bow.addEventListener("pointerdown", (e) => { y0 = e.clientY; bow.setPointerCapture(e.pointerId); });
    bow.addEventListener("pointermove", (e) => {
      if (y0 === null) return;
      const dy = Math.max(0, e.clientY - y0);
      string.style.transform = `scaleY(${1 + dy / 70})`;
      bow.style.transform = `translateY(${dy * 0.3}px)`;
      if (dy > 80) { y0 = null; open(); }
    });
    const back = () => { if (!opened) { string.style.transform = ""; bow.style.transform = ""; } y0 = null; };
    bow.addEventListener("pointerup", back); bow.addEventListener("pointercancel", back);
    keyOpen(bow);
    return el("div", { class: "gesture" }, head, el("div", { class: "g-pull" }, string, bow), el("p", { class: "instr", text: "Tira del lazo hacia abajo" }));
  }

  // ---------------------------------------------------------------- contenido de cada puerta
  function mediaNode(door) {
    if (!door.media) return null;
    if (door.media_kind === "image") {
      const img = el("img", { src: door.media, alt: door.title || `Foto del día ${door.day}` });
      if (door.type === "foto" && door.reveal === "rascar") return [scratchCard(img), el("p", { class: "tip", text: "Rasca con el dedo para descubrirla." })];
      if (door.type === "foto" && door.reveal === "polaroid") return [developPolaroid(img), el("p", { class: "tip", text: "Frota la foto para revelarla." })];
      return img;
    }
    if (door.media_kind === "audio") return el("audio", { src: door.media, controls: true, preload: "metadata" });
    return el("video", { src: door.media, controls: true, playsinline: true, preload: "metadata" });
  }

  function render(door, firstTime) {
    const at = new Date(state[door.day].unlock_at);
    const out = [el("p", { class: "day-label", text: `Día ${door.day}, ${fmtDay.format(at)}` })];
    if (firstTime) out.push(el("p", { class: "new-sticker" }, el("span", { class: "s", text: door.sticker }), "Pegatina nueva para tu álbum"));
    const title = el("h2", { id: "sheet-title", text: door.title || "Para ti" });
    const body = door.body ? el("p", { class: "body", text: door.body }) : null;

    switch (door.type) {
      case "vale": out.push(voucher(door, door.title, body), mediaNode(door)); return out;
      case "rasca": out.push(title, tripleScratch(door, body)); return out;
      case "acertijo": out.push(title, body, riddle(door)); return out;
      case "numero": out.push(title, body, secretNumber(door)); return out;
      case "mision": out.push(title, mission(door)); return out;
      case "fotos": out.push(title, stories(door.photos || []), body); return out;
      case "puzzle": out.push(title, puzzle(door, body)); return out;
      case "test": out.push(title, quiz(door)); return out;
      case "pendiente":
        out.length = 1;
        out.push(el("h2", { id: "sheet-title", text: "Todavía se está envolviendo" }),
          el("p", { class: "body", text: `${boot.sender} aún está preparando este regalo. Vuelve dentro de un rato. 🎀` }));
        return out;
      case "video":
        out.push(title);
        if (door.embed) out.push(el("iframe", { class: "embed yt", src: door.embed, title: door.title || "Vídeo",
          allow: "autoplay; encrypted-media; picture-in-picture; fullscreen", loading: "lazy" }));
        else if (door.url) out.push(el("a", { class: "btn", href: door.url, target: "_blank", rel: "noopener noreferrer", text: "Ver el vídeo" }));
        out.push(mediaNode(door), body);
        return out;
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
          out.push(el("h3", { text: "Todo lo que hemos abierto" }),
            el("div", { class: "gallery" }, door.gallery.map((g) => el("img", { src: g.src, alt: g.title || `Día ${g.day}`, loading: "lazy" }))));
        }
        return out;
      }
      default:
        out.push(title, mediaNode(door), body);
        return out;
    }
  }

  function voucher(door, heading, body) {
    const v = el("div", { class: "voucher" }, el("p", { class: "v-kind", text: "Vale" }), el("h3", { text: heading || "Vale" }), body);
    const used = (when) => v.append(el("span", { class: "stamp-used", text: `Canjeado el ${fmtShort.format(new Date(when))}` }));
    const wrap = [v];
    if (door.redeemed_at) used(door.redeemed_at);
    else {
      const b = el("button", { class: "btn", type: "button", text: "Canjear este vale" });
      b.addEventListener("click", async () => {
        try { const r = await api(`${door.day}/canjear`, { method: "POST" }); used(r.redeemed_at); b.remove(); confetti(60); }
        catch (err) { toast(err.message); }
      });
      wrap.push(b);
    }
    return wrap;
  }

  function riddle(door) {
    if (door.solved) return [el("div", { class: "reward", text: door.reward || "¡Correcto!" }), mediaNode(door)];
    const input = el("input", { type: "text", "aria-label": "Tu respuesta", autocomplete: "off", placeholder: "Tu respuesta" });
    const msg = el("p", { class: "riddle-msg", "aria-live": "polite" });
    const form = el("form", { class: "riddle-form" }, input, el("button", { class: "btn", type: "submit", text: "Comprobar" }));
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const r = await api(`${door.day}/respuesta`, { method: "POST", body: JSON.stringify({ answer: input.value }) });
        if (r.ok) { confetti(); setContent(render(r.door, false)); }
        else { form.classList.remove("shake"); void form.offsetWidth; form.classList.add("shake"); msg.textContent = "Casi. Prueba otra vez."; input.select(); }
      } catch (err) { msg.textContent = err.message; }
    });
    const out = [form, msg];
    if (door.hint) {
      const hb = el("button", { class: "linklike", type: "button", text: "Pedir una pista" });
      hb.addEventListener("click", () => hb.replaceWith(el("p", { class: "riddle-msg", text: `Pista: ${door.hint}` })));
      out.push(hb);
    }
    return out;
  }

  function quiz(door) {
    const KAHOOT = [["#E21B3C", "▲"], ["#1368CE", "◆"], ["#D89E00", "●"], ["#26890C", "■"]];
    const wrap = el("div", { class: "quiz-wrap" });
    const paint = (d) => {
      const tiles = el("div", { class: "quiz" }, (d.options || []).map((o, i) => {
        const cls = ["tile"];
        if (d.played) cls.push(i === d.correct ? "right" : i === d.choice ? "wrong" : "dim");
        return el("button", {
          type: "button", class: cls.join(" "), style: `--k:${KAHOOT[i][0]}`, disabled: d.played || null,
          "aria-label": `${o.text || "Respuesta " + (i + 1)}${d.played && i === d.correct ? ", correcta" : ""}`,
          onclick: () => pick(i),
        }, o.img ? el("img", { src: o.img, alt: "" }) : null,
          el("span", { class: "tl" }, el("b", { "aria-hidden": "true", text: KAHOOT[i][1] }), o.text || ""));
      }));
      const nodes = [door.body ? el("p", { class: "quiz-q", text: door.body }) : null, tiles];
      if (d.played) {
        const ok = d.choice === d.correct;
        nodes.push(el("p", { class: `quiz-verdict ${ok ? "ok" : "ko"}`, text: ok ? "¡Correcto!" : `¡Casi! Era «${d.options[d.correct]?.text || "la marcada"}».` }));
        if (d.reward) nodes.push(el("p", { class: "reward", text: d.reward }));
      } else {
        nodes.push(el("p", { class: "tip", text: "Solo vale la primera respuesta." }));
      }
      wrap.replaceChildren(...nodes.filter(Boolean));
    };
    const pick = async (i) => {
      try {
        const d = await api(`${door.day}/test`, { method: "POST", body: JSON.stringify({ choice: i }) });
        paint(d);
        if (d.choice === d.correct) confetti(); else vibrate([40, 60, 40]);
      } catch (err) { toast(err.message); }
    };
    paint(door);
    return wrap;
  }

  function secretNumber(door) {
    const result = (d) => [
      el("div", { class: "versus" },
        el("div", {}, el("small", { text: "Tu apuesta" }), el("strong", { text: String(d.guess) })),
        el("div", {}, el("small", { text: `${boot.sender} dijo` }), el("strong", { text: String(d.secret) }))),
      el("p", { class: "reward", text: d.guess === d.secret ? `¡Clavado! ${d.reward || ""}`.trim() : (d.reward || "Ahora ya lo sabes.") }),
      mediaNode(d)];
    if (door.played) return result(door);
    const grid = el("div", { class: "numbers" });
    for (let n = 1; n <= 10; n++) {
      grid.append(el("button", { type: "button", text: String(n), onclick: async () => {
        try {
          const d = await api(`${door.day}/numero`, { method: "POST", body: JSON.stringify({ guess: n }) });
          setContent(el("p", { class: "day-label", text: `Día ${door.day}, ${fmtDay.format(new Date(state[door.day].unlock_at))}` }), el("h2", { id: "sheet-title", text: door.title || "Número secreto" }),
            door.body ? el("p", { class: "body", text: door.body }) : null, result(d));
          if (d.guess === d.secret) confetti();
        } catch (err) { toast(err.message); }
      } }));
    }
    return [el("p", { class: "tip", text: "Apuesta un número. Solo vale el primero." }), grid];
  }

  function mission(door) {
    const sentList = el("ul", { class: "sent" });
    const paint = (list) => sentList.replaceChildren(...list.map((r) => el("li", {},
      r.media ? el("img", { src: r.media, alt: "Foto enviada" }) : null, r.text ? el("p", { text: r.text }) : null)));
    paint(door.responses || []);
    const text = el("textarea", { "aria-label": "Tu respuesta", placeholder: `Escribe aquí… solo lo leerá ${boot.sender}`, maxlength: 2000 });
    const file = el("input", { type: "file", accept: "image/*", "aria-label": "Adjuntar foto" });
    const fileLabel = el("span", { text: "Adjuntar foto" });
    file.addEventListener("change", () => { fileLabel.textContent = file.files[0] ? "Foto lista ✓" : "Adjuntar foto"; });
    const send = el("button", { class: "btn", type: "submit", text: "Enviar" });
    const form = el("form", { class: "reply-form" }, text,
      el("div", { class: "row2" }, el("label", { class: "btn ghost small file-btn" }, fileLabel, file), send));
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData();
      fd.append("text", text.value);
      if (file.files[0]) fd.append("file", file.files[0]);
      send.disabled = true; send.textContent = "Enviando…";
      try {
        const d = await api(`${door.day}/mision`, { method: "POST", body: fd });
        paint(d.responses || []);
        text.value = ""; file.value = ""; fileLabel.textContent = "Adjuntar foto";
        toast(boot.preview ? "Vista previa: no se ha guardado." : `¡Enviado! ${boot.sender} lo verá.`);
        confetti(50);
      } catch (err) { toast(err.message); }
      send.disabled = false; send.textContent = "Enviar";
    });
    return [el("div", { class: "mission" }, el("p", { class: "m-kind", text: "Misión de hoy" }), el("p", { class: "m-text", text: door.body || door.title })),
      mediaNode(door), sentList, form];
  }

  function stories(photos) {
    if (!photos.length) return null;
    let i = 0, timer = null;
    const imgs = photos.map((src, k) => el("img", { src, alt: `Foto ${k + 1} de ${photos.length}`, class: k === 0 ? "on" : "" }));
    const bars = el("div", { class: "bars" }, photos.map(() => el("i", {}, el("b"))));
    const box = el("div", { class: "stories", role: "group", "aria-label": "Fotos" }, imgs, bars);
    const show = (n) => {
      i = (n + photos.length) % photos.length;
      imgs.forEach((im, k) => im.classList.toggle("on", k === i));
      [...bars.children].forEach((b, k) => { b.className = k < i ? "done" : k === i ? "on" : ""; });
      clearTimeout(timer);
      if (!reduceMotion && photos.length > 1) timer = setTimeout(() => { if (box.isConnected && i < photos.length - 1) show(i + 1); }, 5000);
    };
    box.append(el("button", { class: "nav prev", type: "button", "aria-label": "Foto anterior", onclick: () => show(i - 1) }),
      el("button", { class: "nav next", type: "button", "aria-label": "Foto siguiente", onclick: () => show(i + 1) }));
    requestAnimationFrame(() => show(0));
    return box;
  }

  function puzzle(door, body) {
    if (!door.media) return body;
    const N = 3, order = [...Array(N * N).keys()];
    // barajar hasta que no esté resuelto
    do { for (let k = order.length - 1; k > 0; k--) { const j = Math.floor(Math.random() * (k + 1)); [order[k], order[j]] = [order[j], order[k]]; } }
    while (order.every((v, k) => v === k));
    const grid = el("div", { class: "puzzle", role: "group", "aria-label": "Puzzle: toca dos piezas para intercambiarlas" });
    const moves = el("span", { text: "0 movimientos" });
    const after = el("div", { hidden: true }, body);
    let sel = null, count = 0;
    const paint = () => {
      grid.replaceChildren(...order.map((piece, pos) => {
        const x = (piece % N) * 50, y = Math.floor(piece / N) * 50;
        return el("button", { type: "button", "data-pos": pos, class: sel === pos ? "sel" : "", "aria-label": `Pieza ${pos + 1}`,
          style: `background-image:url("${door.media}");background-position:${x}% ${y}%` });
      }));
    };
    const solved = () => order.every((v, k) => v === k);
    const finish = () => { grid.classList.add("solved"); after.hidden = false; giveUp.remove(); moves.textContent = count ? `¡Resuelto en ${count} movimiento${count === 1 ? "" : "s"}!` : "Aquí la tienes."; confetti(); };
    grid.addEventListener("click", (e) => {
      const b = e.target.closest("button");
      if (!b || grid.classList.contains("solved")) return;
      const pos = Number(b.dataset.pos);
      if (sel === null) { sel = pos; paint(); return; }
      if (sel !== pos) { [order[sel], order[pos]] = [order[pos], order[sel]]; count++; moves.textContent = `${count} movimiento${count === 1 ? "" : "s"}`; vibrate(8); }
      sel = null; paint();
      if (solved()) finish();
    });
    const giveUp = el("button", { class: "linklike", type: "button", text: "Ver la foto entera", onclick: () => { order.sort((a, b) => a - b); paint(); finish(); } });
    paint();
    return [el("p", { class: "tip", text: "Toca dos piezas para intercambiarlas." }), grid, el("div", { class: "puzzle-meta" }, moves, giveUp), after];
  }

  // ---------------------------------------------------------------- rascar
  function scratchLayer(canvas, host, { label = "Rasca aquí", onDone, threshold = 0.5, round = false } = {}) {
    const ctx = canvas.getContext("2d", { willReadFrequently: true });
    const accent = css("--accent") || "#b3261e";
    const gold = css("--gold") || "#d4af37";
    const paint = () => {
      const r = host.getBoundingClientRect();
      const dpr = Math.min(devicePixelRatio || 1, 2);
      canvas.width = Math.max(1, r.width * dpr); canvas.height = Math.max(1, r.height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.globalCompositeOperation = "source-over";
      ctx.fillStyle = round ? gold : accent; ctx.fillRect(0, 0, r.width, r.height);
      ctx.fillStyle = "rgba(255,255,255,.2)";
      for (let x = -r.height; x < r.width; x += 12) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x + r.height, r.height); ctx.lineTo(x + r.height + 5, r.height); ctx.lineTo(x + 5, 0); ctx.fill(); }
      if (label) {
        ctx.fillStyle = "rgba(255,255,255,.95)"; ctx.font = `600 ${Math.max(13, r.width / (round ? 6 : 14))}px "Instrument Sans", sans-serif`;
        ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(label, r.width / 2, r.height / 2);
      }
      ctx.globalCompositeOperation = "destination-out";
    };
    let down = false, last = null, moves = 0, finished = false;
    const pos = (e) => { const r = canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    const check = () => {
      const { data } = ctx.getImageData(0, 0, canvas.width, canvas.height);
      let clear = 0, total = 0;
      for (let k = 3; k < data.length; k += 4 * 37) { total++; if (data[k] < 40) clear++; }
      if (!finished && clear / total > threshold) { finished = true; canvas.classList.add("done"); onDone?.(); }
    };
    const scratch = (p) => {
      const rad = Math.max(14, canvas.getBoundingClientRect().width / (round ? 6 : 14));
      ctx.lineWidth = rad * 2; ctx.lineCap = "round";
      ctx.beginPath(); ctx.moveTo(...(last || p)); ctx.lineTo(...p); ctx.stroke();
      ctx.beginPath(); ctx.arc(p[0], p[1], rad, 0, Math.PI * 2); ctx.fill();
      last = p;
      if (++moves % 10 === 0) check();
    };
    canvas.addEventListener("pointerdown", (e) => { down = true; last = null; canvas.setPointerCapture(e.pointerId); scratch(pos(e)); });
    canvas.addEventListener("pointermove", (e) => { if (down) scratch(pos(e)); });
    const up = () => { down = false; last = null; check(); };
    canvas.addEventListener("pointerup", up); canvas.addEventListener("pointercancel", up);
    canvas.tabIndex = 0;
    canvas.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); if (!finished) { finished = true; canvas.classList.add("done"); onDone?.(); } } });
    return paint;
  }

  function scratchCard(img) {
    const wrap = el("div", { class: "scratch-wrap" }, img);
    const cv = el("canvas", { "aria-label": "Capa para rascar. Pulsa Intro para descubrir." });
    wrap.append(cv);
    const paint = scratchLayer(cv, img, { onDone: () => { document.querySelector("#sheet .tip")?.remove(); confetti(50); } });
    if (img.complete && img.naturalWidth) requestAnimationFrame(paint); else img.addEventListener("load", paint, { once: true });
    return wrap;
  }

  function tripleScratch(door, body) {
    if (door.redeemed_at) return voucher(door, door.title, body);
    const result = el("div", { hidden: true });
    let left = 3;
    const cells = [0, 1, 2].map(() => {
      const cell = el("div", { class: "cell" }, door.sticker);
      const cv = el("canvas", { "aria-label": "Casilla para rascar. Pulsa Intro para descubrir." });
      cell.append(cv);
      const paint = scratchLayer(cv, cell, { label: "?", round: true, threshold: 0.45, onDone: () => {
        vibrate(15);
        if (--left === 0) {
          confetti();
          result.hidden = false;
          result.replaceChildren(...[el("p", { class: "reward", text: "¡Tres iguales! Has ganado:" }), voucher(door, door.title, body), mediaNode(door)].flat(Infinity).filter(Boolean));
          tip.remove();
        }
      } });
      requestAnimationFrame(() => requestAnimationFrame(paint));
      return cell;
    });
    const tip = el("p", { class: "tip", text: "Rasca las tres casillas. Si salen tres iguales, ganas." });
    return [tip, el("div", { class: "triple" }, cells), result];
  }

  function developPolaroid(img) {
    const fig = el("figure", { class: "polaroid develop" }, img, el("figcaption", { text: " " }));
    let p = 0, last = null;
    const apply = () => {
      img.style.filter = `brightness(${0.25 + 0.75 * p}) sepia(${1 - p}) blur(${8 * (1 - p)}px) contrast(${0.6 + 0.4 * p})`;
    };
    apply();
    const rub = (e) => {
      if (p >= 1) return;
      if (last) p = Math.min(1, p + Math.hypot(e.clientX - last[0], e.clientY - last[1]) / 1400);
      last = [e.clientX, e.clientY];
      apply();
      if (p >= 1) { img.style.filter = ""; document.querySelector("#sheet .tip")?.remove(); confetti(40); }
    };
    fig.addEventListener("pointerdown", (e) => { e.preventDefault(); last = [e.clientX, e.clientY]; fig.setPointerCapture(e.pointerId); });
    fig.addEventListener("pointermove", (e) => { if (e.buttons || e.pointerType === "touch") rub(e); });
    fig.addEventListener("pointerup", () => { last = null; });
    fig.tabIndex = 0;
    fig.setAttribute("aria-label", "Foto por revelar. Frota o pulsa Intro.");
    fig.addEventListener("keydown", (e) => { if (e.key === "Enter") { p = 1; img.style.filter = ""; } });
    return fig;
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
    const colors = ["--accent", "--gold", "--paper"].map(css);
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
    const color = css("--particle");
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
        if (theme === "noche") { ctx.globalAlpha = .25 + .6 * Math.abs(Math.sin(p.p + t * .015 * p.v)); ctx.fillRect(p.x, p.y, p.s * .8, p.s * .8); continue; }
        p.y += p.v * (theme === "romantico" ? .6 : 1); p.x += Math.sin(p.p + p.y / 60) * .3;
        if (p.y > H + 10) { p.y = -10; p.x = Math.random() * W; }
        ctx.globalAlpha = theme === "nieve" ? .9 : .5;
        if (theme === "romantico") heart(p.x, p.y, p.s * 2.4); else { ctx.beginPath(); ctx.arc(p.x, p.y, p.s, 0, 6.28); ctx.fill(); }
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
