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
  var PERDIDO_STATE = "perdido";
  // Motivo de pérdida que impide reabrir el lead (mismo valor del servidor).
  var NO_RECONTACTAR_MOTIVO = "pidió no ser contactado";
  // Estados en los que la ficha no muestra el formulario de agendar (reunion_card.html):
  // «cerrado» y «perdido» no agendan (CRM-EMBUDO-3-TABLERO, AC-3).
  var NO_AGENDA_STATES = ["cerrado", "perdido"];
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

  // Destinos permitidos de una tarjeta: los renderiza el servidor en
  // ``data-move-targets`` (única fuente de las reglas); el cliente nunca los
  // recalcula (CRM-EMBUDO-3-TABLERO).
  function cardMoveTargets(card) {
    var raw = card ? card.getAttribute("data-move-targets") || "" : "";
    if (!raw) {
      return [];
    }
    return raw.split(",").filter(function (value) {
      return value.length > 0;
    });
  }

  function columnAccepts(card, column) {
    if (!card || !column) {
      return false;
    }
    var targets = cardMoveTargets(card);
    var estado = column.getAttribute("data-estado");
    return targets.indexOf(estado) !== -1;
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

  // Tras mover una tarjeta sin recargar, el menú «Mover a…» se reconstruye con los
  // destinos que el servidor devuelve para el nuevo estado (CRM-EMBUDO-3-TABLERO).
  function rebuildCardMoveMenu(card, moveTargets) {
    card.setAttribute("data-move-targets", (moveTargets || []).join(","));
    if (moveTargets && moveTargets.length > 0) {
      card.setAttribute("draggable", "true");
    } else {
      card.removeAttribute("draggable");
    }
    var existing = card.querySelector(".lead-board-card-mover");
    if (existing) {
      existing.remove();
    }
    if (!moveTargets || !moveTargets.length) {
      return;
    }
    var details = global.document.createElement("details");
    details.className = "lead-board-card-mover";
    var summary = global.document.createElement("summary");
    summary.className = "lead-board-card-move-toggle";
    summary.setAttribute("aria-haspopup", "menu");
    var summaryLabel = global.document.createElement("span");
    summaryLabel.textContent = "Mover a…";
    summary.appendChild(summaryLabel);
    details.appendChild(summary);

    var menu = global.document.createElement("div");
    menu.className = "lead-board-card-move-menu";
    menu.setAttribute("role", "menu");
    menu.setAttribute("aria-label", "Mover a…");
    for (var index = 0; index < moveTargets.length; index += 1) {
      var estado = moveTargets[index];
      var column = findColumn(estado);
      var button = global.document.createElement("button");
      button.type = "button";
      button.setAttribute("role", "menuitem");
      button.className = "lead-board-card-move-option";
      button.setAttribute("data-move-to", estado);
      button.textContent = column ? columnTitle(column) : estado;
      menu.appendChild(button);
    }
    details.appendChild(menu);
    card.appendChild(details);
  }

  // Tras mover sin recargar, el bloque de motivo se actualiza con lo que devuelve
  // el servidor (``motivo_perdida``): aparece al pasar a Perdido y desaparece al
  // reabrir, incluido el aviso «No se vuelve a abrir» (CRM-EMBUDO-3-TABLERO, AC-6).
  function updateCardPerdida(card, motivoPerdida) {
    var existing = card.querySelector(".lead-board-card-perdida");
    if (existing) {
      existing.remove();
    }
    if (!motivoPerdida) {
      return;
    }
    var block = global.document.createElement("p");
    block.className = "lead-board-card-perdida";
    var label = global.document.createElement("span");
    label.className = "lead-board-card-perdida-label";
    label.textContent = "Motivo de pérdida:";
    block.appendChild(label);
    var motivo = global.document.createElement("span");
    motivo.textContent = motivoPerdida;
    block.appendChild(motivo);
    if (motivoPerdida === NO_RECONTACTAR_MOTIVO) {
      var alerta = global.document.createElement("span");
      alerta.className = "lead-board-card-perdida-alerta";
      alerta.textContent = "No se vuelve a abrir";
      block.appendChild(alerta);
    }
    var mover = card.querySelector(".lead-board-card-mover");
    if (mover) {
      card.insertBefore(block, mover);
    } else {
      card.appendChild(block);
    }
  }

  // Tras confirmar un movimiento con diálogo, el botón «Mover a…» de origen ya no
  // existe (se reconstruyó); el foco se lleva a la tarjeta movida para no caer en
  // el body (CRM-EMBUDO-3-TABLERO, AC-5).
  function focusCard(card) {
    if (!card) {
      return;
    }
    card.setAttribute("tabindex", "-1");
    if (typeof card.focus === "function") {
      card.focus();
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

  function moveLead(leadId, estado, onSuccess, onError, motivoPerdida, detallePerdida, expectedState) {
    var body = "csrf_token=" + encodeURIComponent(boardCsrf());
    body += "&estado_lead=" + encodeURIComponent(estado);
    if (expectedState) {
      body += "&expected_state=" + encodeURIComponent(expectedState);
    }
    if (motivoPerdida) {
      body += "&motivo_perdida=" + encodeURIComponent(motivoPerdida);
    }
    if (detallePerdida) {
      body += "&detalle_perdida=" + encodeURIComponent(detallePerdida);
    }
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
          onSuccess(result.data);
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
      // agendar (cerrado o perdido), avisa en lugar de navegar y dejar al usuario
      // sin formulario (AC-3).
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
    // Pasar a Perdido siempre pide el motivo (diálogo) antes de llamar al servidor.
    if (estado === PERDIDO_STATE) {
      openPerdidaDialog(card);
      return;
    }
    var target = findColumn(estado);
    if (!target || !columnAccepts(card, target)) {
      return;
    }
    moveCardInto(card, target);
    ensureColumnEmptyState(source);
    updateColumnTotal(source, -1);
    updateColumnTotal(target, 1);
    moveLead(
      leadId,
      estado,
      function (data) {
        // Sin recargar: se conservan la posición, las columnas abiertas y lo
        // cargado con «Ver más» (AC-1). El menú se reconstruye con los destinos
        // que devuelve el servidor para el nuevo estado (F-4).
        notify("Lead movido correctamente.");
        rebuildCardMoveMenu(card, (data && data.move_targets) || []);
        updateCardPerdida(card, (data && data.motivo_perdida) || null);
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
      },
      null,
      null,
      sourceEstado
    );
  }

  // ---------------------------------------------------------------------------
  // Diálogo del motivo de pérdida (CRM-EMBUDO-3-TABLERO, AC-4/AC-5). El <dialog>
  // nativo atrapa el foco y lo devuelve al cerrar; Esc dispara `cancel` y cierra
  // sin llamar al servidor.
  // ---------------------------------------------------------------------------

  var pendingPerdidaCard = null;

  function perdidaDialog() {
    return global.document.getElementById("perdida-dialog");
  }

  function perdidaDialogError() {
    var dialog = perdidaDialog();
    return dialog ? dialog.querySelector("#perdida-dialog-error") : null;
  }

  function updatePerdidaDetailCount() {
    var input = global.document.getElementById("perdida-detalle-input");
    var count = global.document.getElementById("perdida-detalle-count");
    if (input && count) {
      count.textContent = String(input.value.length);
    }
  }

  function resetPerdidaDialog() {
    var dialog = perdidaDialog();
    if (!dialog) {
      return;
    }
    var form = dialog.querySelector("form");
    if (form) {
      form.reset();
    }
    var detail = dialog.querySelector(".perdida-detalle");
    if (detail) {
      detail.setAttribute("hidden", "");
    }
    var confirm = dialog.querySelector("#perdida-confirm");
    if (confirm) {
      confirm.disabled = true;
    }
    var error = dialog.querySelector("#perdida-dialog-error");
    if (error) {
      error.setAttribute("hidden", "");
      error.textContent = "";
    }
    updatePerdidaDetailCount();
  }

  function selectedPerdidaMotivo(dialog) {
    var checked = dialog.querySelector('input[name="motivo_perdida"]:checked');
    return checked ? checked.value : "";
  }

  function openPerdidaDialog(card) {
    var dialog = perdidaDialog();
    if (!dialog || !card) {
      return;
    }
    pendingPerdidaCard = card;
    resetPerdidaDialog();
    if (typeof dialog.showModal === "function") {
      dialog.showModal();
    } else {
      dialog.setAttribute("open", "");
    }
  }

  function closePerdidaDialog() {
    var dialog = perdidaDialog();
    if (!dialog) {
      return;
    }
    if (typeof dialog.close === "function") {
      dialog.close();
      return;
    }
    // Fallback para navegadores sin <dialog>.close(): cerrar quitando `open` y
    // limpiar la referencia y el foco, igual que hace el evento 'close'
    // (CRM-EMBUDO-3-AJUSTES, F-4).
    dialog.removeAttribute("open");
    var card = pendingPerdidaCard;
    pendingPerdidaCard = null;
    resetPerdidaDialog();
    focusCard(card);
  }

  function confirmPerdida(card) {
    var dialog = perdidaDialog();
    if (!dialog || !card) {
      return;
    }
    var motivo = selectedPerdidaMotivo(dialog);
    if (!motivo) {
      return;
    }
    var detalleInput = dialog.querySelector("#perdida-detalle-input");
    var detalle = detalleInput ? detalleInput.value.trim() : "";
    var target = findColumn(PERDIDO_STATE);
    var source = card.closest(".board-col");
    if (!target || !source) {
      return;
    }
    var sourceEstado = cardEstado(card);
    moveCardInto(card, target);
    ensureColumnEmptyState(source);
    updateColumnTotal(source, -1);
    updateColumnTotal(target, 1);
    moveLead(
      card.getAttribute("data-id-lead"),
      PERDIDO_STATE,
      function (data) {
        notify("Lead movido correctamente.");
        rebuildCardMoveMenu(card, (data && data.move_targets) || []);
        updateCardPerdida(card, (data && data.motivo_perdida) || null);
        setColumnMoreOffset(source);
        setColumnMoreOffset(target);
        closePerdidaDialog();
        focusCard(card);
      },
      function (message) {
        // Si el servidor rechaza, la tarjeta vuelve y el mensaje se ve en el
        // propio diálogo, que permanece abierto para corregir (AC-3).
        moveCardInto(card, source);
        ensureColumnEmptyState(target);
        updateColumnTotal(source, 1);
        updateColumnTotal(target, -1);
        setColumnMoreOffset(source);
        setColumnMoreOffset(target);
        var error = perdidaDialogError();
        if (error) {
          error.textContent = message;
          error.removeAttribute("hidden");
        } else {
          notify(message);
        }
      },
      motivo,
      detalle,
      sourceEstado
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

  // Marca durante el arrastre las columnas que no son destino válido para esta
  // tarjeta (CRM-EMBUDO-3-TABLERO, AC-3): se ven no disponibles y no aceptan.
  // La columna de origen nunca se marca como no disponible (CRM-EMBUDO-3-AJUSTES,
  // AC-5): soltar en la propia columna es un no-op, no un destino rechazado.
  function markDropTargetsForCard(card) {
    var columns = boardRoot() ? boardRoot().querySelectorAll(".board-col") : [];
    var source = card.closest(".board-col");
    for (var index = 0; index < columns.length; index += 1) {
      var column = columns[index];
      if (column === source) {
        column.classList.remove("board-col-no-drop");
        continue;
      }
      if (columnAccepts(card, column)) {
        column.classList.remove("board-col-no-drop");
      } else {
        column.classList.add("board-col-no-drop");
      }
    }
  }

  function clearDropTargets() {
    var columns = global.document.querySelectorAll(".board-col-drop-target, .board-col-no-drop");
    for (var index = 0; index < columns.length; index += 1) {
      columns[index].classList.remove("board-col-drop-target");
      columns[index].classList.remove("board-col-no-drop");
    }
  }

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
    markDropTargetsForCard(card);
  });

  global.document.addEventListener("dragend", function () {
    var cards = global.document.querySelectorAll(".lead-board-card-dragging");
    for (var index = 0; index < cards.length; index += 1) {
      cards[index].classList.remove("lead-board-card-dragging");
    }
    clearDropTargets();
    draggedCard = null;
  });

  global.document.addEventListener("dragover", function (event) {
    if (!draggedCard || !boardCanMove()) {
      return;
    }
    var target = event.target;
    var column = target && typeof target.closest === "function" ? target.closest(".board-col") : null;
    if (!column || !columnAccepts(draggedCard, column)) {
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
    if (!draggedCard || !column || !columnAccepts(draggedCard, column)) {
      return;
    }
    event.preventDefault();
    column.classList.remove("board-col-drop-target");
    var card = draggedCard;
    draggedCard = null;
    handleMove(card, column.getAttribute("data-estado"));
  });

  // Diálogo del motivo de pérdida: confirmar habilita solo con un motivo elegido;
  // «otro» muestra el detalle opcional; cancelar y Esc cierran sin enviar nada.
  global.document.addEventListener("submit", function (event) {
    var target = event.target;
    if (!target || target.id !== "perdida-dialog-form") {
      return;
    }
    event.preventDefault();
    if (pendingPerdidaCard) {
      confirmPerdida(pendingPerdidaCard);
    }
  });

  global.document.addEventListener("click", function (event) {
    var target = event.target;
    if (!target || !target.closest || target.id !== "perdida-cancel") {
      return;
    }
    closePerdidaDialog();
  });

  global.document.addEventListener("change", function (event) {
    var target = event.target;
    if (!target) {
      return;
    }
    if (target.name === "motivo_perdida") {
      var dialog = perdidaDialog();
      var confirm = dialog ? dialog.querySelector("#perdida-confirm") : null;
      if (confirm) {
        confirm.disabled = selectedPerdidaMotivo(dialog) === "";
      }
      var detalle = dialog ? dialog.querySelector(".perdida-detalle") : null;
      if (detalle) {
        if (target.value === "otro") {
          detalle.removeAttribute("hidden");
        } else {
          detalle.setAttribute("hidden", "");
        }
      }
    }
  });

  global.document.addEventListener("input", function (event) {
    var target = event.target;
    if (target && target.id === "perdida-detalle-input") {
      updatePerdidaDetailCount();
    }
  });

  // ``cancel`` y ``close`` de <dialog> no burbujean: se escuchan en fase de captura
  // para que Esc cierre el diálogo y limpie ``pendingPerdidaCard`` (AC-5). El cierre
  // y el retorno del foco se resuelven en 'close', que el navegador dispara justo
  // después de 'cancel' al cerrar con Esc.
  global.document.addEventListener("cancel", function (event) {
    var target = event.target;
    if (target && target.id === "perdida-dialog") {
      // Nada que limpiar aquí: 'close' se encarga del cleanup y del foco.
    }
  }, true);

  global.document.addEventListener("close", function (event) {
    var target = event.target;
    if (target && target.id === "perdida-dialog") {
      var card = pendingPerdidaCard;
      pendingPerdidaCard = null;
      resetPerdidaDialog();
      // AC-2 (CRM-EMBUDO-3-AJUSTES): al cerrar con Cancelar o Esc sin confirmar,
      // el foco vuelve a la tarjeta que abrió el diálogo; el <dialog> nativo no
      // puede devolverlo al botón «Mover a…» porque ese menú quedó cerrado
      // (display: none).
      focusCard(card);
    }
  }, true);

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
