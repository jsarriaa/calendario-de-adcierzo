// Editor: copiar enlaces, mostrar campos según el tipo de puerta y grabar notas de voz.
(() => {
  "use strict";

  document.querySelectorAll("[data-copy]").forEach((b) => {
    b.addEventListener("click", async () => {
      const input = document.getElementById(b.dataset.copy);
      try { await navigator.clipboard.writeText(input.value); } catch { input.select(); document.execCommand("copy"); }
      const old = b.textContent;
      b.textContent = "Copiado";
      setTimeout(() => { b.textContent = old; }, 1500);
    });
  });

  const type = document.getElementById("type");
  if (!type) return;

  const labels = {
    title: { vale: "Qué vale (ej.: «Vale por una cena»)", acertijo: "Título", final: "Título del final" },
    body: { acertijo: "La pregunta del acertijo", vale: "Condiciones o detalles", foto: "Pie de foto", audio: "Texto que acompaña al audio",
      video: "Texto que acompaña al vídeo", cancion: "Por qué esta canción", final: "Tu carta final" },
    file: { foto: "Foto", audio: "Nota de voz o audio", video: "Vídeo", acertijo: "Foto de premio (se ve al acertar)",
      carta: "Foto (opcional)", vale: "Imagen (opcional)", final: "Foto (opcional). Las fotos de los días anteriores se muestran solas." },
  };
  const defaults = { title: "Título", body: "Texto", file: "Archivo" };

  function sync() {
    const t = type.value;
    document.querySelectorAll("[data-show]").forEach((n) => { n.hidden = !n.dataset.show.split(" ").includes(t); });
    for (const key of Object.keys(defaults)) {
      const l = document.querySelector(`[data-label-for="${key}"]`);
      if (l) l.firstChild.textContent = labels[key][t] || defaults[key];
    }
    document.getElementById("answers").required = t === "acertijo";
  }
  type.addEventListener("change", sync);
  sync();

  // Grabar nota de voz directamente desde el móvil
  const rec = document.getElementById("rec");
  const stateEl = document.getElementById("rec-state");
  const play = document.getElementById("rec-play");
  const file = document.getElementById("file");
  if (!rec || !window.MediaRecorder || !navigator.mediaDevices) { rec?.closest(".recorder")?.remove(); return; }
  let recorder = null, chunks = [], timer = null;
  rec.addEventListener("click", async () => {
    if (recorder && recorder.state === "recording") { recorder.stop(); return; }
    let stream;
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
    catch { stateEl.textContent = "No hay permiso para usar el micrófono."; return; }
    const mime = ["audio/webm;codecs=opus", "audio/mp4", "audio/webm"].find((m) => MediaRecorder.isTypeSupported(m)) || "";
    recorder = new MediaRecorder(stream, mime ? { mimeType: mime } : {});
    chunks = [];
    recorder.ondataavailable = (e) => chunks.push(e.data);
    recorder.onstop = () => {
      stream.getTracks().forEach((t) => t.stop());
      clearInterval(timer);
      const blobType = recorder.mimeType.split(";")[0] || "audio/webm";
      const blob = new Blob(chunks, { type: blobType });
      const ext = blobType.includes("mp4") ? "m4a" : "webm";
      const dt = new DataTransfer();
      dt.items.add(new File([blob], `nota-de-voz.${ext}`, { type: blobType }));
      file.files = dt.files;
      play.src = URL.createObjectURL(blob);
      play.hidden = false;
      rec.textContent = "Grabar de nuevo";
      stateEl.textContent = "Grabada. Pulsa «Guardar puerta» para subirla.";
    };
    recorder.start();
    const t0 = Date.now();
    rec.textContent = "Parar";
    stateEl.replaceChildren(Object.assign(document.createElement("span"), { className: "rec-dot" }), " Grabando 0 s");
    timer = setInterval(() => { stateEl.lastChild.textContent = ` Grabando ${Math.round((Date.now() - t0) / 1000)} s`; }, 500);
  });
})();
