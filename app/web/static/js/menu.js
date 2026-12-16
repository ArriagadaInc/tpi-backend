// Barra superior: las opciones se juntan en un menú de hamburguesa cuando no caben en una línea.
// Solo actúa en las barras marcadas con data-nav-collapsible (más de dos opciones).
(() => {
  function init() {
    const bar = document.querySelector(".topbar[data-nav-collapsible]");
    if (!bar) {
      return;
    }
    const toggle = bar.querySelector("[data-nav-toggle]");
    const menu = bar.querySelector(".topbar-nav");
    if (!toggle || !menu) {
      return;
    }

    const setOpen = (open) => {
      menu.classList.toggle("is-open", open);
      toggle.setAttribute("aria-expanded", String(open));
      toggle.setAttribute("aria-label", open ? "Cerrar menú" : "Abrir menú");
    };
    const overflows = () => bar.scrollWidth > bar.clientWidth;

    // Primero la barra completa, después más apretada y recién entonces la hamburguesa.
    const fit = () => {
      setOpen(false);
      bar.classList.remove("is-tight", "is-compact", "is-tiny");
      bar.classList.add("is-ready");
      if (overflows()) {
        bar.classList.add("is-tight");
      }
      if (overflows()) {
        bar.classList.remove("is-tight");
        bar.classList.add("is-compact");
      }
      if (overflows()) {
        bar.classList.add("is-tiny");
      }
    };

    let width = 0;
    new ResizeObserver(() => {
      if (bar.clientWidth !== width) {
        width = bar.clientWidth;
        fit();
      }
    }).observe(bar);
    document.fonts.ready.then(fit);
    // Los logos pueden llegar después de la primera medida.
    window.addEventListener("load", fit);

    toggle.addEventListener("click", () => setOpen(!menu.classList.contains("is-open")));
    document.addEventListener("click", (event) => {
      if (!menu.contains(event.target) && !toggle.contains(event.target)) {
        setOpen(false);
      }
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && menu.classList.contains("is-open")) {
        setOpen(false);
        toggle.focus();
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
