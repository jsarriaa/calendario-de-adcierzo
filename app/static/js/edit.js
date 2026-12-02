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
    title: { vale: "Qué vale (ej.: «Vale por una cena»)", rasca: "El premio (ej.: «Vale por una cena»)", acertijo: "Título",
      numero: "Título", final: "Título del final", mision: "Título", test: "Título (ej.: «¿Cuánto me conoces?»)" },
    body: { acertijo: "La pregunta del acertijo", vale: "Condiciones o detalles", rasca: "Condiciones o detalles",
      foto: "Pie de foto", fotos: "Texto que acompaña a las fotos", puzzle: "Texto que se ve al terminar el puzzle",
      audio: "Texto que acompaña al audio", video: "Texto que acompaña al vídeo", cancion: "Por qué esta canción",
      numero: "La pregunta (ej.: «Del 1 al 10, ¿cuánto me haces reír?»)", mision: "La misión o la pregunta que le haces",
      test: "La pregunta del test",
      final: "Tu carta final" },
    file: { foto: "Foto", puzzle: "Foto del puzzle", audio: "Nota de voz o audio", video: "Vídeo",
      acertijo: "Foto de premio (se ve al acertar)", numero: "Foto de premio (se ve después de apostar)",
      carta: "Foto (opcional)", vale: "Imagen (opcional)", rasca: "Imagen (opcional, se ve tras rascar)",
      final: "Foto (opcional). Las fotos de los días anteriores se muestran solas." },
    reward: { numero: "Lo que verá después de apostar", test: "Lo que verá después de contestar" },
    url: { video: "Enlace del vídeo de YouTube (o sube el vídeo abajo)" },
  };
  const defaults = { title: "Título", body: "Texto", file: "Archivo", reward: "Lo que verá al acertar", url: "Enlace de la canción" };
  const help = {
    carta: "Un texto, con una foto si quieres.",
    foto: "Una foto. Puede verse directamente, tener que rascarla o revelarse como una polaroid.",
    fotos: "Varias fotos que se pasan tocando la pantalla.",
    puzzle: "La foto aparece desordenada en 9 piezas; tiene que recomponerla intercambiándolas.",
    rasca: "Tres casillas para rascar que siempre dan premio. Después puede canjear el vale.",
    numero: "Apuesta un número del 1 al 10 y luego ve el tuyo. Verás su apuesta aquí.",
    mision: "Le pides algo y puede contestarte con texto o con una foto. Verás sus respuestas aquí.",
    vale: "Un vale que canjea con un botón. Verás aquí cuándo lo ha canjeado.",
    acertijo: "Tiene que acertar la respuesta para ver el premio.",
    test: "Como un Kahoot: elige entre 2 y 4 respuestas de colores. Verás aquí qué contestó.",
    video: "Pega un enlace de YouTube o sube un vídeo corto.",
  };

  function sync() {
    const t = type.value;
    document.querySelectorAll("[data-show]").forEach((n) => { n.hidden = !n.dataset.show.split(" ").includes(t); });
    for (const key of Object.keys(defaults)) {
      const l = document.querySelector(`[data-label-for="${key}"]`);
      if (l) l.firstChild.textContent = labels[key][t] || defaults[key];
    }
    document.getElementById("answers").required = t === "acertijo";
    document.getElementById("number").required = t === "numero";
    document.getElementById("type-help").textContent = help[t] || "";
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
