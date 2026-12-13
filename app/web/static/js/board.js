// Alternador Lista/Tablero para la bandeja de leads (CRM-UI-4-TABLERO-LECTURA, AC-1)
// y movimiento de tarjetas entre estados (CRM-UI-5-TABLERO-MOVER).
// Cliente-only: la preferencia de vista vive en localStorage y nunca se envía al
// servidor. El movimiento reutiliza la ruta JSON del tablero y el mismo servicio de
// cambio de estado de la ficha; el cliente solo refleja lo que el servidor permite.
//
// Solo actúa cuando la página tiene el tablero. Es un archivo externo same-origin,
// compatible con la Content-Security-Policy `script-src 'self'`.
(function (global) {
  "use strict";

  var STORAGE_KEY = "tpi-board-view";
  var LIST = "list";
  var BOARD = "board";
  var AGENDA_STATE = "reunion_agendada";
  // Estados en los que la ficha no muestra el formulario de agendar (reunion_card.html):
  // «Reunión agendada» no debe navegar a una ficha sin formulario (CRM-UI-5-AJUSTES, AC-3).
  var NO_AGENDA_STATES = ["cerrado", "perdido", "no_interesado", "datos_erroneos", "no_contactado"];
  var NO_AGENDA_WARNING =
    "No se puede agendar una reunión para un lead en este estado. Ábrelo desde su ficha para revisarlo.";
  var ACTIVE_MEETING_WARNING =
    "Este lead ya tiene una reunión agendada. Ábrelo desde su ficha para reagendarla o cancelarla.";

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

  // ---------------------------------------------------------------------------
  // Movimiento de tarjetas (CRM-UI-5). El servidor es la única fuente de permisos
  // y estados permitidos; el cliente solo refleja lo que recibe renderizado.
  // ---------------------------------------------------------------------------

  function boardRoot() {
    return global.document.querySelector(".board-kanban");
  }

  function boardCanMove() {
    var el = boardRoot();
    return !!el && el.getAttribute("data-can-move") === "true";
  }

  function boardCsrf() {
    var el = boardRoot();
    return el ? el.getAttribute("data-csrf") || "" : "";
  }

  function boardAgendaState() {
    var el = boardRoot();
    return el ? el.getAttribute("data-agenda-state") || AGENDA_STATE : AGENDA_STATE;
  }

  function notify(message) {
    if (typeof global.showToast === "function") {
      global.showToast(message);
    }
  }

  function findColumn(estado) {
    var el = boardRoot();
    if (!el) {
      return null;
    }
    var columns = el.querySelectorAll(".board-col");
    for (var index = 0; index < columns.length; index += 1) {
      if (columns[index].getAttribute("data-estado") === estado) {
        return columns[index];
      }
    }
    return null;
  }

  function moveCardInto(card, column) {
    var container = column.querySelector(".board-col-cards");
    if (!container) {
      return;
    }
    var empty = container.querySelector(".board-col-empty");
    if (empty) {
      empty.remove();
    }
    container.appendChild(card);
  }

  function updateColumnTotal(column, delta) {
    var total = column.querySelector(".board-col-total");
    if (!total) {
      return;
    }
    var current = parseInt(total.textContent, 10);
    if (!isFinite(current)) {
      return;
    }
    total.textContent = String(current + delta);
  }

  function cardEstado(card) {
    var column = card.closest(".board-col");
    return column ? column.getAttribute("data-estado") : null;
  }

  function columnTitle(column) {
    var title = column.querySelector(".board-col-title");
    return title ? title.textContent.trim() : "";
  }

  // Devuelve la columna al estado vacío cuando queda sin tarjetas: el total baja a
  // cero pero el «Sin leads» vuelve a aparecer sin recargar el tablero (AC-1).
  function ensureColumnEmptyState(column) {
    var container = column.querySelector(".board-col-cards");
    if (!container) {
      return;
    }
    if (
      !container.querySelector(".lead-board-card") &&
      !container.querySelector(".board-col-empty")
    ) {
      var empty = global.document.createElement("p");
      empty.className = "board-col-empty";
      empty.textContent = "Sin leads";
      container.appendChild(empty);
    }
  }

  // Tras mover una tarjeta sin recargar, su menú «Mover a…» deja de ofrecer el
  // estado actual y vuelve a ofrecer el de origen (CRM-UI-5-AJUSTES, AC-4).
  function syncCardMoveMenu(card, previousEstado, previousLabel) {
    var menu = card.querySelector(".lead-board-card-move-menu");
    if (!menu) {
      return;
    }
    var current = cardEstado(card);
    var options = menu.querySelectorAll(".lead-board-card-move-option");
    for (var index = 0; index < options.length; index += 1) {
      if (options[index].getAttribute("data-move-to") === current) {
        options[index].remove();
      }
    }
    // El estado de origen solo vuelve al menú si su columna es un destino válido
    // (data-can-drop); un estado prohibido (p. ej. «asignado») no se reofrece
    // (CRM-UI-5-AJUSTES, F-2).
    var previousColumn = previousEstado ? findColumn(previousEstado) : null;
    var canDrop =
      !!previousColumn && previousColumn.getAttribute("data-can-drop") === "true";
    if (
      previousEstado &&
      previousLabel &&
      canDrop &&
      !menu.querySelector('[data-move-to="' + previousEstado + '"]')
    ) {
      var button = global.document.createElement("button");
      button.type = "button";
      button.setAttribute("role", "menuitem");
      button.className = "lead-board-card-move-option";
      button.setAttribute("data-move-to", previousEstado);
      button.textContent = previousLabel;
      menu.appendChild(button);
    }
  }

  function openAgendaForm(card) {
    var link = card.querySelector(".lead-board-card-link");
    var url = link ? link.getAttribute("data-detail-url") || link.getAttribute("href") : null;
    if (!url) {
      return;
    }
    var separator = url.indexOf("?") >= 0 ? "&" : "?";
    // El ancla #agendar-form baja la vista hasta el formulario ya desplegado (AC-3).
    global.location.href = url + separator + "agendar=1#agendar-form";
  }

  function moveLead(leadId, estado, onSuccess, onError) {
    var body = "csrf_token=" + encodeURIComponent(boardCsrf());
    body += "&estado_lead=" + encodeURIComponent(estado);
    var request;
    try {
      request = global.fetch("/leads/tablero/" + encodeURIComponent(leadId) + "/mover", {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: body,
        credentials: "same-origin",
      });
    } catch (error) {
      onError("No fue posible mover el lead.");
      return;
    }
    request
      .then(function (response) {
        return response.json().then(function (data) {
          return { status: response.status, data: data };
        });
      })
      .then(function (result) {
        if (result.status === 200 && result.data && result.data.ok) {
          onSuccess();
        } else {
          onError((result.data && result.data.error) || "No fue posible mover el lead.");
        }
      })
      .catch(function () {
        onError("No fue posible mover el lead.");
      });
  }

  // «Ver más» pide la siguiente página con un offset renderizado en el servidor.
  // Al mover tarjetas sin recargar, ese offset queda desactualizado y la siguiente
  // página saltaría o repetiría tarjetas; se recalcula con el número real de
  // tarjetas visibles en la columna (CRM-UI-5-AJUSTES, F-4).
  function setColumnMoreOffset(column) {
    var more = column ? column.querySelector(".board-col-more") : null;
    if (!more) {
      return;
    }
    var container = column.querySelector(".board-col-cards");
    var count = container ? container.querySelectorAll(".lead-board-card").length : 0;
    var url = more.getAttribute("hx-get");
    if (!url) {
      return;
    }
    more.setAttribute("hx-get", replaceOffsetParam(url, count));
    // htmx 1.9.12 fija la ruta del verbo al procesar el nodo; tras cambiar
    // hx-get hay que reprocesar el botón para que la petición use el offset
    // recalculado y «Ver más» no salte ni repita tarjetas (CRM-UI-5-AJUSTES, F-1).
    if (
      typeof global.htmx !== "undefined" &&
      typeof global.htmx.process === "function"
    ) {
      global.htmx.process(more);
    }
  }

  function replaceOffsetParam(url, count) {
    var marker = "offset=";
    var start = url.indexOf(marker);
    if (start === -1) {
      return url;
    }
    var end = url.indexOf("&", start);
    if (end === -1) {
      end = url.length;
    }
    return url.slice(0, start + marker.length) + String(count) + url.slice(end);
  }

  function handleMove(card, estado) {
    var leadId = card.getAttribute("data-id-lead");
    var source = card.closest(".board-col");
    if (!leadId || !source) {
      return;
    }
    var sourceEstado = cardEstado(card);
    // Soltar en su propia columna no hace nada (AC-4): ni aviso, ni llamada al
    // servidor, ni navegación. También aplica después de mover, sin recargar.
    if (estado === sourceEstado) {
      return;
    }
    if (estado === boardAgendaState()) {
      // «Reunión agendada» abre el formulario de la ficha; si el lead no permite
      // agendar (estados cerrados o ficha sin formulario), avisa en lugar de
      // navegar y dejar al usuario sin formulario (AC-3).
      if (NO_AGENDA_STATES.indexOf(sourceEstado) !== -1) {
        notify(NO_AGENDA_WARNING);
        return;
      }
      // Un lead con una reunión vigente fuera de «Reunión agendada» tampoco puede
      // agendar una nueva: la ficha mostraría «Reagendar» y no el formulario
      // (CRM-UI-5-AJUSTES, F-3). El servidor marca estas tarjetas con
      // data-tiene-reunion-vigente.
      if (card.getAttribute("data-tiene-reunion-vigente") === "true") {
        notify(ACTIVE_MEETING_WARNING);
        return;
      }
      openAgendaForm(card);
      return;
    }
    var target = findColumn(estado);
    if (!target || target.getAttribute("data-can-drop") !== "true") {
      return;
    }
    var sourceLabel = columnTitle(source);
    moveCardInto(card, target);
    ensureColumnEmptyState(source);
    updateColumnTotal(source, -1);
    updateColumnTotal(target, 1);
    moveLead(
      leadId,
      estado,
      function () {
        // Sin recargar: se conservan la posición, las columnas abiertas y lo
        // cargado con «Ver más» (AC-1). Solo se actualiza el menú de la tarjeta
        // y el offset de «Ver más» de las dos columnas afectadas (F-4).
        notify("Lead movido correctamente.");
        syncCardMoveMenu(card, sourceEstado, sourceLabel);
        setColumnMoreOffset(source);
        setColumnMoreOffset(target);
      },
      function (message) {
        // Si el servidor rechaza, la tarjeta vuelve enseguida a su columna (AC-1).
        notify(message);
        moveCardInto(card, source);
        ensureColumnEmptyState(target);
        updateColumnTotal(source, 1);
        updateColumnTotal(target, -1);
        setColumnMoreOffset(source);
        setColumnMoreOffset(target);
      }
    );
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

  global.document.addEventListener("click", function (event) {
    var target = event.target;
    if (!target || typeof target.closest !== "function") {
      return;
    }
    var option = target.closest(".lead-board-card-move-option");
    if (!option) {
      return;
    }
    var card = option.closest(".lead-board-card");
    var estado = option.getAttribute("data-move-to");
    if (!card || !estado || !boardCanMove()) {
      return;
    }
    var details = option.closest(".lead-board-card-mover");
    if (details) {
      details.removeAttribute("open");
    }
    handleMove(card, estado);
  });

  // Arrastrar una tarjeta a otra columna (AC-2). El arrastre nunca es la única
  // forma: «Mover a…» cubre teclado y táctil (AC-3).
  var draggedCard = null;

  global.document.addEventListener("dragstart", function (event) {
    var target = event.target;
    if (!target || typeof target.closest !== "function" || !boardCanMove()) {
      return;
    }
    var card = target.closest(".lead-board-card");
    if (!card || card.getAttribute("draggable") !== "true") {
      return;
    }
    // El menú «Mover a…» no inicia arrastre.
    if (target.closest(".lead-board-card-mover")) {
      event.preventDefault();
      return;
    }
    draggedCard = card;
    if (event.dataTransfer) {
      event.dataTransfer.setData("text/plain", card.getAttribute("data-id-lead") || "");
      event.dataTransfer.effectAllowed = "move";
    }
    card.classList.add("lead-board-card-dragging");
  });

  global.document.addEventListener("dragend", function () {
    var cards = global.document.querySelectorAll(".lead-board-card-dragging");
    for (var index = 0; index < cards.length; index += 1) {
      cards[index].classList.remove("lead-board-card-dragging");
    }
    var columns = global.document.querySelectorAll(".board-col-drop-target");
    for (var colIndex = 0; colIndex < columns.length; colIndex += 1) {
      columns[colIndex].classList.remove("board-col-drop-target");
    }
    draggedCard = null;
  });

  global.document.addEventListener("dragover", function (event) {
    if (!draggedCard || !boardCanMove()) {
      return;
    }
    var target = event.target;
    var column = target && typeof target.closest === "function" ? target.closest(".board-col") : null;
    if (!column || column.getAttribute("data-can-drop") !== "true") {
      return;
    }
    event.preventDefault();
    if (event.dataTransfer) {
      event.dataTransfer.dropEffect = "move";
    }
    var current = global.document.querySelector(".board-col-drop-target");
    if (current && current !== column) {
      current.classList.remove("board-col-drop-target");
    }
    column.classList.add("board-col-drop-target");
  });

  global.document.addEventListener("drop", function (event) {
    var target = event.target;
    var column = target && typeof target.closest === "function" ? target.closest(".board-col") : null;
    if (!draggedCard || !column || column.getAttribute("data-can-drop") !== "true") {
      return;
    }
    event.preventDefault();
    column.classList.remove("board-col-drop-target");
    var card = draggedCard;
    draggedCard = null;
    handleMove(card, column.getAttribute("data-estado"));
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
