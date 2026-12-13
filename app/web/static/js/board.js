// Alternador Lista/Tablero para la bandeja de leads (CRM-UI-4-TABLERO-LECTURA, AC-1).
// Cliente-only: la preferencia vive en localStorage y nunca se envía al servidor.
//
// Solo actúa cuando la página tiene el botón de alternancia (solo /leads) y el
// contenedor del tablero. Se carga en todas las páginas (defer) pero no hace nada
// fuera de /leads. Es un archivo externo same-origin, compatible con la
// Content-Security-Policy `script-src 'self'`.
(function (global) {
  "use strict";

  var STORAGE_KEY = "tpi-board-view";
  var LIST = "list";
  var BOARD = "board";

  function normalize(value) {
    return value === BOARD ? BOARD : LIST;
  }

  function getStorage() {
    try {
      return global.localStorage || null;
    } catch (error) {
      return null;
    }
  }

  function readStored() {
    var storage = getStorage();
    if (!storage) {
      return LIST;
    }
    try {
      return normalize(storage.getItem(STORAGE_KEY));
    } catch (error) {
      return LIST;
    }
  }

  function store(view) {
    var storage = getStorage();
    if (!storage) {
      return false;
    }
    try {
      storage.setItem(STORAGE_KEY, normalize(view));
      return true;
    } catch (error) {
      return false;
    }
  }

  function root() {
    return global.document.documentElement;
  }

  function syncToggles(view) {
    var toggles = global.document.querySelectorAll("[data-board-toggle]");
    for (var index = 0; index < toggles.length; index += 1) {
      toggles[index].setAttribute("aria-pressed", view === BOARD ? "true" : "false");
    }
  }

  function apply(view) {
    var normalized = normalize(view);
    root().setAttribute("data-board-view", normalized);
    syncToggles(normalized);
    return normalized;
  }

  function boardFragment() {
    return global.document.getElementById("tablero-fragment");
  }

  function loadBoard() {
    var fragment = boardFragment();
    if (!fragment || typeof global.htmx === "undefined") {
      return;
    }
    global.htmx.ajax("GET", "/leads/tablero" + global.location.search, {
      target: "#tablero-fragment",
      swap: "innerHTML",
    });
  }

  function toggle() {
    var next = apply(readStored() === BOARD ? LIST : BOARD);
    store(next);
    if (next === BOARD) {
      // Siempre recarga: si los filtros cambiaron en modo Lista, el fragmento
      // pudo quedar desactualizado.
      loadBoard();
    }
    return next;
  }

  // Cargado al final del documento: restaura la preferencia y, si era tablero,
  // pide el fragmento.
  global.document.addEventListener("DOMContentLoaded", function () {
    var view = readStored();
    apply(view);
    if (view === BOARD) {
      loadBoard();
    }
  });

  global.document.addEventListener("click", function (event) {
    var target = event.target;
    if (!target || typeof target.closest !== "function") {
      return;
    }

    var toggleButton = target.closest("[data-board-toggle]");
    if (toggleButton) {
      toggle();
      return;
    }

    // Abrir/plegar una columna inactiva del tablero (AC-3).
    var columnHead = target.closest(".board-col-head");
    if (columnHead) {
      var column = columnHead.closest(".board-col");
      if (column) {
        var collapsed = column.classList.toggle("board-col-collapsed");
        columnHead.setAttribute("aria-expanded", collapsed ? "false" : "true");
      }
    }
  });

  // Cuando cambian los filtros de la Lista (HTMX recarga #board-fragment), si el
  // tablero está activo lo recargamos con los nuevos parámetros de la URL (AC-6).
  global.document.addEventListener("htmx:afterSwap", function (event) {
    if (readStored() !== BOARD) {
      return;
    }
    var detail = event.detail || {};
    if (detail.target && detail.target.id === "board-fragment") {
      loadBoard();
    }
  });

  global.TpiBoard = {
    STORAGE_KEY: STORAGE_KEY,
    normalize: normalize,
    readStored: readStored,
    store: store,
    apply: apply,
    toggle: toggle,
    loadBoard: loadBoard,
  };
})(window);
