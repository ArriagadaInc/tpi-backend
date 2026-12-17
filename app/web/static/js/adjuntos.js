// Adjuntos de una nota: arrastrar y soltar, lista de lo elegido y quitar antes de guardar.
// El servidor sigue validando todo; estos avisos solo evitan el viaje de ida y vuelta.
(() => {
  // Marca la zona como mejorada por JavaScript: el CSS usa .dropzone.is-js para
  // mostrar la zona personalizada de arrastre y ocultar el input nativo. Sin JS
  // queda el input nativo visible (selector del navegador) y sin texto de arrastre.
  document.querySelectorAll("[data-dropzone]").forEach((zona) => {
    zona.classList.add("is-js");
  });

  const EXTENSIONES = /\.(png|jpe?g|pdf)$/i;
  const MAXIMO_BYTES = 10 * 1024 * 1024;
  const MAXIMO_ARCHIVOS = 5;
  const elegidos = new WeakMap();

  const traeArchivos = (event) =>
    Boolean(event.dataTransfer) && Array.from(event.dataTransfer.types).includes("Files");
  const zonaDe = (nodo) => {
    const formulario = nodo instanceof Element ? nodo.closest("form") : null;
    return formulario ? formulario.querySelector("[data-dropzone]") : null;
  };
  const peso = (bytes) =>
    bytes >= 1024 * 1024
      ? `${(bytes / 1024 / 1024).toFixed(1).replace(".", ",")} MB`
      : `${Math.max(1, Math.round(bytes / 1024))} KB`;

  function crear(etiqueta, clase, texto) {
    const nodo = document.createElement(etiqueta);
    nodo.className = clase;
    if (texto) {
      nodo.textContent = texto;
    }
    return nodo;
  }

  function pintar(zona) {
    const entrada = zona.querySelector('input[type="file"]');
    const lista = zona.querySelector("[data-dropzone-files]");
    const archivos = elegidos.get(zona) || [];
    const transferencia = new DataTransfer();
    archivos.forEach((archivo) => transferencia.items.add(archivo));
    entrada.files = transferencia.files;

    lista.replaceChildren(
      ...archivos.map((archivo, posicion) => {
        const item = crear("li", "dropzone-file");
        const tipo = /\.pdf$/i.test(archivo.name) ? "PDF" : "Imagen";
        const texto = crear("span", "dropzone-file-text");
        texto.append(
          crear("strong", "dropzone-file-name", archivo.name),
          crear("small", "dropzone-file-size", peso(archivo.size)),
        );
        const quitar = crear("button", "dropzone-remove", "Quitar");
        quitar.type = "button";
        quitar.setAttribute("aria-label", `Quitar ${archivo.name}`);
        quitar.addEventListener("click", () => {
          elegidos.set(zona, archivos.filter((_, i) => i !== posicion));
          avisar(zona, []);
          pintar(zona);
        });
        item.append(crear("span", "dropzone-badge", tipo), texto, quitar);
        return item;
      }),
    );
    zona.classList.toggle("has-files", archivos.length > 0);
  }

  function avisar(zona, mensajes) {
    const aviso = zona.querySelector("[data-dropzone-error]");
    aviso.textContent = mensajes.join(" ");
    aviso.hidden = mensajes.length === 0;
  }

  function agregar(zona, nuevos) {
    const archivos = [...(elegidos.get(zona) || [])];
    const mensajes = [];
    Array.from(nuevos).forEach((archivo) => {
      const repetido = archivos.some((a) => a.name === archivo.name && a.size === archivo.size);
      if (repetido) {
        return;
      }
      if (!EXTENSIONES.test(archivo.name)) {
        mensajes.push(`«${archivo.name}» no se puede adjuntar: solo PNG, JPEG o PDF.`);
      } else if (archivo.size > MAXIMO_BYTES) {
        mensajes.push(`«${archivo.name}» pesa más de 10 MB.`);
      } else if (archivos.length >= MAXIMO_ARCHIVOS) {
        mensajes.push(`«${archivo.name}» quedó fuera: máximo ${MAXIMO_ARCHIVOS} por nota.`);
      } else {
        archivos.push(archivo);
      }
    });
    elegidos.set(zona, archivos);
    avisar(zona, mensajes);
    pintar(zona);
  }

  document.addEventListener("change", (event) => {
    const zona = event.target.closest?.("[data-dropzone]");
    if (zona && event.target.type === "file") {
      agregar(zona, event.target.files);
    }
  });

  document.addEventListener("dragover", (event) => {
    if (!traeArchivos(event)) {
      return;
    }
    // Sin esto, soltar fuera de la zona abre el archivo y se pierde la nota escrita.
    event.preventDefault();
    const zona = zonaDe(event.target);
    event.dataTransfer.dropEffect = zona ? "copy" : "none";
    document.querySelectorAll("[data-dropzone]").forEach((otra) => {
      otra.classList.toggle("is-dragover", otra === zona);
    });
  });

  document.addEventListener("dragleave", (event) => {
    if (!event.relatedTarget) {
      document.querySelectorAll("[data-dropzone]").forEach((zona) => {
        zona.classList.remove("is-dragover");
      });
    }
  });

  document.addEventListener("drop", (event) => {
    if (!traeArchivos(event)) {
      return;
    }
    event.preventDefault();
    const zona = zonaDe(event.target);
    document.querySelectorAll("[data-dropzone]").forEach((otra) => {
      otra.classList.remove("is-dragover");
    });
    if (zona) {
      agregar(zona, event.dataTransfer.files);
    }
  });
})();
