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
  var leadIds = [];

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
    leadIds = [];
  }

  function escapeRegExp(value) {
    return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  function buildLeadLinkRegex(ids) {
    var fullPatterns = [];
    var prefixCounts = {};
    var idByPrefix = {};
    ids.forEach(function (id) {
      if (typeof id !== "string" || !id) {
        return;
      }
      fullPatterns.push(escapeRegExp(id));
      var prefix = id.slice(0, 8);
      prefixCounts[prefix] = (prefixCounts[prefix] || 0) + 1;
      idByPrefix[prefix] = id;
    });
    var prefixPatterns = [];
    Object.keys(idByPrefix).forEach(function (prefix) {
      // La abreviación solo se enlaza si corresponde a un único id recibido.
      if (prefixCounts[prefix] === 1) {
        prefixPatterns.push(escapeRegExp(prefix) + "(?:\\.\\.\\.)?");
      }
    });
    var patterns = fullPatterns.concat(prefixPatterns);
    if (!patterns.length) {
      return null;
    }
    return new RegExp("(" + patterns.join("|") + ")", "gi");
  }

  function leadIdForMatch(match) {
    var bare = match.replace(/\.+$/, "");
    var lower = bare.toLowerCase();
    for (var i = 0; i < leadIds.length; i++) {
      if (leadIds[i].toLowerCase() === lower) {
        return leadIds[i];
      }
      if (leadIds[i].slice(0, 8).toLowerCase() === lower) {
        return leadIds[i];
      }
    }
    return null;
  }

  function createLeadLink(id) {
    var link = document.createElement("a");
    link.className = "assistant-lead-link";
    link.href = "/leads/" + id;
    link.target = "_blank";
    link.rel = "noopener";
    link.textContent = "Ver lead " + id.slice(0, 8);
    return link;
  }

  function renderAssistantText(bubble, text) {
    var regex = buildLeadLinkRegex(leadIds);
    if (!regex) {
      bubble.textContent = text;
      return;
    }
    text.split(regex).forEach(function (segment) {
      if (segment === "") {
        return;
      }
      var id = leadIdForMatch(segment);
      if (id) {
        bubble.appendChild(createLeadLink(id));
      } else {
        bubble.appendChild(document.createTextNode(segment));
      }
    });
  }

  function accumulateLeadIds(ids) {
    if (!Array.isArray(ids)) {
      return;
    }
    ids.forEach(function (id) {
      if (typeof id === "string" && id && leadIds.indexOf(id) === -1) {
        leadIds.push(id);
      }
    });
  }

  function addMessage(role, text, toolLabels) {
    var row = document.createElement("div");
    row.className = "assistant-message assistant-message--" + role;
    var bubble = document.createElement("div");
    bubble.className = "assistant-bubble";
    if (role === "assistant") {
      renderAssistantText(bubble, text);
    } else {
      bubble.textContent = text;
    }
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

  function createButlerIcon() {
    var svg = svgEl("svg", {
      class: "assistant-butler-icon",
      viewBox: "0 0 32 32",
      fill: "none",
      "aria-hidden": "true",
      focusable: "false",
    });
    svg.appendChild(
      svgEl("path", {
        d: "M12.9 4.8C13.6 3.5 15.2 3 16.9 3.1C20.2 3.3 22.3 5.5 22.2 9.4C22.2 10.3 22 11.1 21.8 11.7C22.6 11.8 23 12.4 22.8 13.5C22.6 14.7 22.1 15.6 21.4 15.8C20.6 18.4 18.6 20.6 16 20.6C13.4 20.6 11.4 18.4 10.6 15.8C9.9 15.6 9.4 14.7 9.2 13.5C9 12.4 9.4 11.8 10.2 11.7C9.8 10.5 9.6 8.8 10 7.1C10.4 5.5 11.6 4.7 12.9 4.8Z",
        fill: "currentColor",
      })
    );
    svg.appendChild(
      svgEl("path", {
        d: "M10.4 23C10.4 22.5 10.8 22.2 11.3 22.4L14.8 23.8V26.4L11.3 27.8C10.8 28 10.4 27.7 10.4 27.2V23Z",
        fill: "currentColor",
      })
    );
    svg.appendChild(
      svgEl("path", {
        d: "M21.6 23C21.6 22.5 21.2 22.2 20.7 22.4L17.2 23.8V26.4L20.7 27.8C21.2 28 21.6 27.7 21.6 27.2V23Z",
        fill: "currentColor",
      })
    );
    svg.appendChild(
      svgEl("rect", {
        x: "14.5",
        y: "23.6",
        width: "3",
        height: "3",
        rx: "0.9",
        fill: "currentColor",
      })
    );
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
    bubble.setAttribute("role", "status");
    var icon = document.createElement("span");
    icon.className = "assistant-thinking-icon";
    icon.appendChild(createButlerIcon());
    bubble.appendChild(icon);
    bubble.appendChild(document.createTextNode("Pensando..."));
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
          accumulateLeadIds(result.data.lead_ids);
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
