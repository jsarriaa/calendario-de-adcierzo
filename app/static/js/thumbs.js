// Miniatura al lado de cada foto elegida (y de cada enlace de imagen), con una × para quitarla.
(() => {
  "use strict";
  const MAX_MB = Number(document.body.dataset.maxMb || 40);
  const fmt = (b) => (b > 1048576 ? `${(b / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`);

  function holder(input) {
    const anchor = input.closest(".file-btn") || input;
    let box = anchor.nextElementSibling;
    if (!box || !box.classList.contains("thumb-preview")) {
      box = document.createElement("span");
      box.className = "thumb-preview";
      box.setAttribute("aria-live", "polite");
      anchor.after(box);
    }
    return box;
  }

  function clearBtn(onClear) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "thumb-x";
    b.textContent = "×";
    b.setAttribute("aria-label", "Quitar");
    b.addEventListener("click", onClear);
    return b;
  }

  function showFile(input) {
    const box = holder(input);
    const f = input.files[0];
    box.replaceChildren();
    box.classList.remove("bad");
    const label = input.closest(".file-btn")?.querySelector("span");
    if (!f) { box.hidden = true; return; }
    box.hidden = false;
    const name = document.createElement("span");
    name.className = "thumb-name";
    const isHeic = /\.(heic|heif)$/i.test(f.name) || /hei[cf]/i.test(f.type);
    if (f.type.startsWith("image/") && !isHeic) {
      const img = document.createElement("img");
      img.alt = "";
      img.src = URL.createObjectURL(f);
      img.onload = () => URL.revokeObjectURL(img.src);
      box.append(img);
    } else {
      const ico = document.createElement("span");
      ico.className = "thumb-ico";
      ico.textContent = f.type.startsWith("video/") ? "🎬" : f.type.startsWith("audio/") ? "🎙️" : "🖼️";
      box.append(ico);
    }
    name.textContent = `${fmt(f.size)}${isHeic ? " · HEIC, se convertirá al guardar" : ""}`;
    if (f.size > MAX_MB * 1048576) {
      box.classList.add("bad");
      name.textContent = `Demasiado grande (${fmt(f.size)}). Máximo ${MAX_MB} MB.`;
    }
    box.append(name, clearBtn(() => { input.value = ""; input.dispatchEvent(new Event("change", { bubbles: true })); }));
    if (label) label.textContent = "Cambiar foto";
  }

  function showUrl(input) {
    const box = holder(input);
    const v = input.value.trim();
    box.replaceChildren();
    box.classList.remove("bad");
    if (!/^https?:\/\/\S+$/i.test(v)) { box.hidden = !v; if (v) { box.classList.add("bad"); box.textContent = "El enlace tiene que empezar por https://"; } return; }
    box.hidden = false;
    const img = document.createElement("img");
    img.alt = "";
    img.referrerPolicy = "no-referrer";
    const name = document.createElement("span");
    name.className = "thumb-name";
    name.textContent = "Comprobando…";
    img.onload = () => { name.textContent = "Imagen encontrada"; };
    img.onerror = () => { box.classList.add("bad"); img.remove(); name.textContent = "No se ve como imagen. Copia el enlace de la imagen (clic derecho → copiar dirección de la imagen)."; };
    img.src = v;
    box.append(img, name, clearBtn(() => { input.value = ""; showUrl(input); }));
  }

  const isImgUrl = (el) => el.type === "url" && /(imgurl|optimg\d|cover_url)$/.test(el.name || "");
  document.addEventListener("change", (e) => {
    const t = e.target;
    if (t.matches?.("input[type=file]")) showFile(t);
    else if (t.matches?.("input[type=url]") && isImgUrl(t)) showUrl(t);
  });
  let timer;
  document.addEventListener("input", (e) => {
    const t = e.target;
    if (t.matches?.("input[type=url]") && isImgUrl(t)) { clearTimeout(timer); timer = setTimeout(() => showUrl(t), 500); }
  });
})();
