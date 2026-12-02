// Cuestionario: una idea por día, que se puede cambiar, con su tipo de regalo y sus campos.
(() => {
  "use strict";
  const Q = JSON.parse(document.getElementById("qboot").textContent);
  const $ = (id) => document.getElementById(id);
  const form = $("new-form");
  const daysBox = $("days");
  const saved = Q.form || {};
  const KAHOOT = [["#E21B3C", "▲"], ["#1368CE", "◆"], ["#D89E00", "●"], ["#26890C", "■"]];

  function el(tag, attrs = {}, ...kids) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === "class") n.className = v;
      else if (k === "text") n.textContent = v;
      else if (k.startsWith("on") && typeof v === "function") n.addEventListener(k.slice(2), v);
      else if (v !== null && v !== undefined && v !== false) n.setAttribute(k, v === true ? "" : v);
    }
    for (const c of kids.flat(Infinity)) if (c) n.append(c);
    return n;
  }
  const recipient = () => $("recipient_name").value.trim() || "esa persona";
  const nameIn = (t) => (t || "").replaceAll("{name}", recipient());
  const relation = () => form.querySelector("input[name=relation]:checked")?.value || "pareja";
  const numDays = () => Math.min(31, Math.max(1, parseInt($("num_days").value, 10) || 24));

  // Misma elección que prompts.pick() en el servidor
  function plan(rel, n) {
    const all = Q.plans[rel] || Q.plans.pareja;
    const chosen = [...all].sort((a, b) => a.prio - b.prio).slice(0, Math.max(0, n - 1)).sort((a, b) => a.day - b.day);
    const used = new Set(chosen.map((p) => p.q));
    const spare = Q.ideas.carta.filter((i) => !used.has(i.q));
    for (let i = 0; chosen.length < n - 1; i++) {
      const s = spare[i] || { title: "Otra cosa que quiero decirte", q: `Otra cosa que quieras decirle (${i + 1})` };
      chosen.push({ type: "carta", title: s.title, q: s.q, help: "", extra: null });
    }
    return chosen;
  }

  // ------------------------------------------------------------ bloques de campos por tipo
  const field = (label, input, help) => el("div", { class: "qf" }, el("label", {}, label, help ? el("span", { class: "help", text: help }) : null), input);
  const text = (name, ph = "", type = "text") => el("input", { type, name, placeholder: ph });
  const area = (name, ph = "", rows = 3) => el("textarea", { name, placeholder: ph, rows });

  function groups(d) {
    const k = (f) => `d${d}_${f}`;
    const opts = [1, 2, 3, 4].map((i) => el("div", { class: "opt", style: `--k:${KAHOOT[i - 1][0]}` },
      el("span", { class: "shape", "aria-hidden": "true", text: KAHOOT[i - 1][1] }),
      el("input", { type: "text", name: k(`opt${i}`), placeholder: `Respuesta ${i}${i > 2 ? " (opcional)" : ""}`, "aria-label": `Respuesta ${i}` }),
      el("label", { class: "ok", title: "Es la correcta" }, el("input", { type: "radio", name: k("correct"), value: String(i), "aria-label": `La respuesta ${i} es la correcta` }), "✓"),
      el("details", { class: "optimg" }, el("summary", { text: "Imagen" }),
        el("input", { type: "url", name: k(`optimg${i}`), placeholder: "Enlace de una imagen (https://…)", "aria-label": `Enlace de imagen para la respuesta ${i}` }),
        el("input", { type: "file", name: k(`optfile${i}`), accept: "image/*", "aria-label": `Foto para la respuesta ${i}` }))));
    return {
      carta: [field("Lo que leerá", area(k("body"), "Escríbelo como se lo dirías", 4))],
      foto: [field("Pie de foto (opcional)", area(k("body"), "", 2))],
      puzzle: [field("Lo que leerá al terminar el puzzle (opcional)", area(k("body"), "", 2))],
      video: [field("Enlace del vídeo", text(k("url"), "https://youtu.be/…", "url"), "De YouTube. También puedes subir un vídeo abajo."),
        field("Texto (opcional)", area(k("body"), "", 2))],
      cancion: [field("Enlace de la canción", text(k("url"), "https://open.spotify.com/… o https://youtu.be/…", "url"), "De Spotify o YouTube."),
        field("Por qué esta canción (opcional)", area(k("body"), "", 2))],
      vale: [field("Vale por…", text(k("body"), "un desayuno en la cama")), field("Condiciones (opcional)", text(k("note")))],
      rasca: [field("Premio: vale por…", text(k("body"), "una cena donde tú elijas"), "Rascará tres casillas y siempre gana esto."), field("Condiciones (opcional)", text(k("note")))],
      mision: [field("La misión o la pregunta", area(k("body"), "", 3), "Te contestará con texto o una foto.")],
      test: [field("La pregunta", text(k("body"))), el("p", { class: "help", text: "Escribe 2, 3 o 4 respuestas y marca la correcta con ✓. Cada una puede llevar imagen." }), el("div", { class: "opts" }, opts),
        field("Lo que verá después (opcional)", text(k("reward")))],
      numero: [field("La pregunta (del 1 al 10)", text(k("body"))),
        el("div", { class: "row" }, field("Tu número", el("input", { type: "number", min: 1, max: 10, name: k("number") })), field("Lo que verá después (opcional)", text(k("reward"))))],
      acertijo: [field("La pregunta", text(k("body"))),
        el("div", { class: "row" }, field("Respuesta", text(k("answers")), "Varias válidas con «|»."), field("Pista (opcional)", text(k("hint")))),
        field("Lo que verá al acertar (opcional)", text(k("reward")))],
    };
  }
  const WITH_MEDIA = new Set(["carta", "foto", "puzzle", "video", "vale", "rasca", "mision"]);
  const QUESTION_TYPES = new Set(["test", "numero", "acertijo", "mision"]);

  function mediaBlock(d) {
    const file = el("input", { type: "file", name: `d${d}_file`, accept: "image/*" });
    const label = el("span", { text: "Subir foto" });
    file.addEventListener("change", () => { label.textContent = file.files[0] ? "Archivo listo ✓" : (file.accept.includes("video") ? "Subir vídeo" : "Subir foto"); update(); });
    return el("div", { class: "qmedia" },
      el("label", { class: "btn ghost small file-btn" }, label, file),
      el("input", { type: "url", name: `d${d}_imgurl`, placeholder: "o pega el enlace de una imagen", "aria-label": "Enlace de una imagen de internet" }));
  }

  function dayBlock(d, idea) {
    const g = groups(d);
    const typeSel = el("select", { name: `d${d}_type`, "aria-label": `Tipo de regalo del día ${d}` },
      Object.entries(Q.types).map(([t, l]) => el("option", { value: t, text: l })));
    const ideaText = el("span", { class: "idea-q" });
    const qInput = el("input", { type: "hidden", name: `d${d}_q` });
    const titleIn = el("input", { type: "text", name: `d${d}_title`, maxlength: 120, "aria-label": "Título que verá" });
    const groupBoxes = Object.fromEntries(Object.entries(g).map(([t, nodes]) => [t, el("fieldset", { class: "qgroup", "data-t": t }, nodes)]));
    const media = mediaBlock(d);
    const block = el("section", { class: "qday", "data-day": d },
      el("div", { class: "qhead" }, el("span", { class: "qnum", text: d }), typeSel),
      el("p", { class: "idea" }, el("span", { "aria-hidden": "true", text: "💡 " }), ideaText, " ",
        el("button", { type: "button", class: "linklike", text: "Otra idea", onclick: () => nextIdea() })),
      qInput, field("Título", titleIn), Object.values(groupBoxes), media);
    let cur = { ...idea };
    let ideaIdx = -1;

    function showIdea() {
      ideaText.textContent = nameIn(cur.q) + (cur.help ? ` (${nameIn(cur.help)})` : "");
      qInput.value = nameIn(cur.q);
    }
    function activeBody() { return groupBoxes[typeSel.value]?.querySelector(`[name="d${d}_body"]`); }
    function setType(t, keepText = true) {
      const prev = activeBody()?.value || "";
      typeSel.value = t;
      for (const [k, box] of Object.entries(groupBoxes)) { const on = k === t; box.hidden = !on; box.disabled = !on; }
      media.hidden = !WITH_MEDIA.has(t);
      media.querySelectorAll("input").forEach((i) => { i.disabled = media.hidden; });
      const file = media.querySelector("input[type=file]");
      file.accept = t === "video" ? "video/*,image/*" : "image/*";
      media.querySelector("input[type=url]").hidden = t === "video";
      if (!file.files.length) media.querySelector(".file-btn span").textContent = t === "video" ? "Subir vídeo" : "Subir foto";
      const body = activeBody();
      if (body && keepText && prev && !body.value) body.value = prev;
      if (body && QUESTION_TYPES.has(t) && !body.value && !block.dataset.touched && cur.fromBank) body.value = nameIn(cur.q);
      update();
    }
    function nextIdea() {
      const list = Q.ideas[typeSel.value] || Q.ideas.carta;
      ideaIdx = (ideaIdx + 1) % list.length;
      if (list[ideaIdx].q === cur.q && list.length > 1) ideaIdx = (ideaIdx + 1) % list.length;
      const body = activeBody();
      const wasIdea = body && body.value === nameIn(cur.q);
      cur = { ...list[ideaIdx], help: "", fromBank: true };
      showIdea();
      if (!titleIn.dataset.edited) titleIn.value = cur.title;
      if (body && QUESTION_TYPES.has(typeSel.value) && (wasIdea || !body.value)) body.value = nameIn(cur.q);
    }
    titleIn.addEventListener("input", () => { titleIn.dataset.edited = "1"; });
    typeSel.addEventListener("change", () => { ideaIdx = -1; setType(typeSel.value); if (!(cur.type === typeSel.value)) nextIdea(); });
    block.addEventListener("input", (e) => { if (e.target !== titleIn) block.dataset.touched = "1"; update(); });
    block.refreshName = showIdea;
    block.setIdea = (idea2) => { cur = { ...idea2 }; titleIn.value = cur.title; showIdea(); setType(cur.type, false); };
    block.setIdea(idea);
    // recuperar lo escrito si el formulario volvió con un error
    for (const input of block.querySelectorAll("[name]")) {
      const v = saved[input.name];
      if (v === undefined || input.type === "file") continue;
      if (input.type === "radio") input.checked = input.value === v;
      else if (input.name === `d${d}_type`) setType(v);
      else input.value = v;
    }
    if (saved[`d${d}_title`]) titleIn.dataset.edited = "1";
    return block;
  }

  function finalBlock(n) {
    const block = el("section", { class: "qday final", "data-day": n },
      el("div", { class: "qhead" }, el("span", { class: "qnum", text: n }), el("strong", { text: "El gran final" })),
      el("p", { class: "idea", text: "💡 Tu carta del último día. Se mostrarán solas todas las fotos del mes." }),
      field("Tu carta final", area(`d${n}_body`, "", 5)), mediaBlock(n));
    block.addEventListener("input", update);
    const b = block.querySelector("textarea");
    if (saved[`d${n}_body`]) b.value = saved[`d${n}_body`];
    return block;
  }

  function build() {
    const n = numDays(), rel = relation();
    const old = new Map([...daysBox.querySelectorAll(".qday:not(.final)")].map((b) => [Number(b.dataset.day), b]));
    const ideas = plan(rel, n);
    const blocks = ideas.map((idea, i) => {
      const d = i + 1, prev = old.get(d);
      if (prev && prev.dataset.touched) return prev;      // no tocar lo que ya ha escrito
      if (prev) { prev.setIdea(idea); return prev; }
      return dayBlock(d, idea);
    });
    const oldFinal = daysBox.querySelector(".qday.final");
    const fin = oldFinal && Number(oldFinal.dataset.day) === n ? oldFinal : finalBlock(n);
    if (oldFinal && fin !== oldFinal) { const t = oldFinal.querySelector("textarea").value; fin.querySelector("textarea").value = t; }
    daysBox.replaceChildren(...blocks, fin);
    update();
  }

  // ------------------------------------------------------------ progreso
  function hasContent(block) {
    const t = block.querySelector("select")?.value || "final";
    const v = (f) => (block.querySelector(`[name$="_${f}"]:not(:disabled)`)?.value || "").trim();
    const media = [...block.querySelectorAll(".qmedia input:not(:disabled)")].some((i) => (i.type === "file" ? i.files.length : i.value.trim()));
    switch (t) {
      case "foto": case "puzzle": return media;
      case "video": return !!v("url") || media;
      case "cancion": return !!v("url");
      case "test": return !!v("body") && [1, 2, 3, 4].filter((i) => v(`opt${i}`) || v(`optimg${i}`)).length >= 2 && !!block.querySelector(`[name$="_correct"]:checked`);
      case "numero": return !!v("body") && !!v("number");
      case "acertijo": return !!v("body") && !!v("answers");
      default: return !!v("body") || media;
    }
  }
  function update() {
    const blocks = [...daysBox.querySelectorAll(".qday")];
    let done = 0;
    for (const b of blocks) { const ok = hasContent(b); b.classList.toggle("ok", ok); done += ok; }
    const left = blocks.length - done;
    $("progress").textContent = left ? `${done} de ${blocks.length} días listos. Los ${left} restantes quedarán pendientes.` : `¡Los ${blocks.length} días tienen contenido!`;
  }

  form.querySelectorAll("input[name=relation]").forEach((r) => r.addEventListener("change", build));
  $("num_days").addEventListener("change", build);
  $("recipient_name").addEventListener("input", () => daysBox.querySelectorAll(".qday").forEach((b) => b.refreshName?.()));
  build();
})();
