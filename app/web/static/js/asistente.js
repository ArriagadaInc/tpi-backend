/* Asistente TPI (CRM-ASISTENTE-MCP-1, AC-5): burbuja flotante y panel de chat.
   Sin scripts inline, sin innerHTML con salida del modelo/usuario y sin style="".
   Construye el DOM con createElement/textContent contra XSS. */
(function () {
  "use strict";

  var widget = document.getElementById("assistant-widget");
  if (!widget) {
    return;
  }

  var fab = document.getElementById("assistant-fab");
  var panel = document.getElementById("assistant-panel");
  var closeButton = document.getElementById("assistant-close");
  var clearButton = document.getElementById("assistant-clear");
  var messages = document.getElementById("assistant-messages");
  var form = document.getElementById("assistant-composer");
  var input = document.getElementById("assistant-input");

  var csrf = widget.getAttribute("data-csrf") || "";
  var maxChars = parseInt(widget.getAttribute("data-max-chars") || "1000", 10);
  var history = [];

  function openPanel() {
    panel.hidden = false;
    fab.setAttribute("aria-expanded", "true");
    input.focus();
  }

  function closePanel() {
    panel.hidden = true;
    fab.setAttribute("aria-expanded", "false");
    fab.focus();
  }

  function clearConversation() {
    messages.textContent = "";
    history = [];
  }

  function addMessage(role, text, toolLabels) {
    var row = document.createElement("div");
    row.className = "assistant-message assistant-message--" + role;
    var bubble = document.createElement("div");
    bubble.className = "assistant-bubble";
    bubble.textContent = text;
    row.appendChild(bubble);
    if (toolLabels && toolLabels.length) {
      var tags = document.createElement("div");
      tags.className = "assistant-tags";
      toolLabels.forEach(function (label) {
        var tag = document.createElement("span");
        tag.className = "assistant-tag";
        tag.textContent = "MCP · " + label;
        tags.appendChild(tag);
      });
      row.appendChild(tags);
    }
    messages.appendChild(row);
    messages.scrollTop = messages.scrollHeight;
  }

  function svgEl(tag, attrs) {
    var node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    Object.keys(attrs).forEach(function (key) {
      node.setAttribute(key, attrs[key]);
    });
    return node;
  }

  function createBrainIcon() {
    var svg = svgEl("svg", {
      class: "assistant-brain-icon",
      viewBox: "0 0 24 24",
      "aria-hidden": "true",
      focusable: "false",
    });
    svg.appendChild(
      svgEl("path", {
        d: "M9.5 3.2a3 3 0 0 0-3 3c0 .5.1.9.3 1.3A3.5 3.5 0 0 0 5 10.5c0 .9.3 1.7.9 2.3a3 3 0 0 0 1.1 6.2 3 3 0 0 0 4.5 2.5h1a3 3 0 0 0 4.5-2.5 3 3 0 0 0 1.1-6.2c.6-.6.9-1.4.9-2.3a3.5 3.5 0 0 0-1.8-3.2c.2-.4.3-.8.3-1.3a3 3 0 0 0-3-3h-.7a3 3 0 0 0-3.4-1.8Z",
      })
    );
    svg.appendChild(svgEl("path", { d: "M8.5 11.5c.7 1 1.3 1.6 3.5 1.6s2.8-.6 3.5-1.6" }));
    svg.appendChild(svgEl("path", { d: "M8.5 16c.7 1 1.3 1.6 3.5 1.6s2.8-.6 3.5-1.6" }));
    return svg;
  }

  function setThinking(active) {
    var current = document.getElementById("assistant-thinking");
    if (!active) {
      if (current) {
        current.remove();
      }
      return;
    }
    if (current) {
      return;
    }
    var row = document.createElement("div");
    row.className = "assistant-message assistant-message--assistant";
    row.id = "assistant-thinking";
    var bubble = document.createElement("div");
    bubble.className = "assistant-bubble assistant-thinking";
    bubble.setAttribute("aria-label", "El asistente está pensando");
    bubble.appendChild(createBrainIcon());
    row.appendChild(bubble);
    messages.appendChild(row);
    messages.scrollTop = messages.scrollHeight;
  }

  function send(question) {
    var text = question || input.value;
    if (!text || !text.trim()) {
      return;
    }
    text = text.trim();
    if (text.length > maxChars) {
      text = text.slice(0, maxChars);
    }
    addMessage("user", text, []);
    input.value = "";
    setThinking(true);

    fetch("/asistente/preguntar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mensaje: text, csrf_token: csrf, historial: history }),
    })
      .then(function (response) {
        return response
          .json()
          .catch(function () {
            return {};
          })
          .then(function (data) {
            return { ok: response.ok, data: data };
          });
      })
      .then(function (result) {
        setThinking(false);
        if (result.ok && result.data && typeof result.data.reply === "string") {
          history.push({ role: "user", content: text });
          history.push({ role: "assistant", content: result.data.reply });
          addMessage("assistant", result.data.reply, result.data.tools_used || []);
        } else {
          var message = (result.data && result.data.error) || "No pude obtener una respuesta.";
          addMessage("assistant", message, []);
        }
      })
      .catch(function () {
        setThinking(false);
        addMessage("assistant", "No pude conectar con el asistente.", []);
      });
  }

  fab.addEventListener("click", function () {
    if (panel.hidden) {
      openPanel();
    } else {
      closePanel();
    }
  });

  closeButton.addEventListener("click", closePanel);
  clearButton.addEventListener("click", clearConversation);

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    send();
  });

  input.addEventListener("keydown", function (event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      send();
    }
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && !panel.hidden) {
      closePanel();
    }
  });

  var chips = document.querySelectorAll(".assistant-chip");
  Array.prototype.forEach.call(chips, function (chip) {
    chip.addEventListener("click", function () {
      send(chip.getAttribute("data-question"));
    });
  });
})();
