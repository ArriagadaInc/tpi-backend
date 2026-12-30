// Disponibilidad del responsable dentro del formulario de agendar/reagendar
// (CRM-PROD-AJUSTES-B-2 AC-1). Sin scripts en linea ni estilos en linea: este
// archivo se carga con defer y versioned_static desde base.html.
//
// El formulario se ordena Responsable -> Duracion -> Fecha y, al completarse, se
// consulta GET /agenda/disponibilidad (sin PII) para mostrar bloques de inicio cada
// 30 minutos dentro de 09:00..19:00 etiquetados con el rango real de la duracion
// elegida. La hora elegida alimenta un campo oculto name="hora" (no se digita).
(() => {
  const HORA_INI = 9;
  const HORA_FIN = 19;
  const PASO = 30;
  const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
  const DIAS = ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"];

  const dos = (numero) => String(numero).padStart(2, "0");
  const aHora = (minutos) => `${dos(Math.floor(minutos / 60))}:${dos(minutos % 60)}`;
  const aMinutos = (hhmm) => {
    const partes = /^(\d{2}):(\d{2})$/.exec(hhmm || "");
    if (!partes) {
      return null;
    }
    return Number(partes[1]) * 60 + Number(partes[2]);
  };

  const esFinDeSemana = (fechaISO) => {
    const partes = /^(\d{4})-(\d{2})-(\d{2})$/.exec(fechaISO || "");
    if (!partes) {
      return false;
    }
    const fecha = new Date(Number(partes[1]), Number(partes[2]) - 1, Number(partes[3]));
    return fecha.getDay() === 0 || fecha.getDay() === 6;
  };

  const formatearFecha = (fechaISO) => {
    const partes = /^(\d{4})-(\d{2})-(\d{2})$/.exec(fechaISO || "");
    if (!partes) {
      return fechaISO || "";
    }
    const fecha = new Date(Number(partes[1]), Number(partes[2]) - 1, Number(partes[3]));
    return `${DIAS[fecha.getDay()]} ${fecha.getDate()} ${MESES[fecha.getMonth()]} ${fecha.getFullYear()}`;
  };

  // Franjas de inicio cada 30 minutos dentro de 09:00..19:00, cada una con el rango
  // real de la duracion elegida; se omiten las que exceden las 19:00.
  const franjasDelDia = (duracion) => {
    const franjas = [];
    for (let minuto = HORA_INI * 60; minuto + duracion <= HORA_FIN * 60; minuto += PASO) {
      franjas.push({ inicio: minuto, fin: minuto + duracion });
    }
    return franjas;
  };

  const marcarOcupadas = (franjas, ocupados) => {
    const tomadas = (ocupados || [])
      .map((bloque) => ({ inicio: aMinutos(bloque.inicio), fin: aMinutos(bloque.fin) }))
      .filter((bloque) => bloque.inicio !== null && bloque.fin !== null);
    return franjas.map((franja) => ({
      ...franja,
      ocupada: tomadas.some(
        (bloque) => franja.inicio < bloque.fin && franja.fin > bloque.inicio,
      ),
    }));
  };

  const nombreResponsable = (form) => {
    const radio = form.querySelector('input[name="responsable_id"]:checked');
    if (!radio) {
      return "";
    }
    const card = radio.closest(".choice-card");
    const fuerte = card && card.querySelector(".choice-text strong");
    return fuerte ? fuerte.textContent.trim() : "";
  };

  const pintar = (rejilla, franjas, campoHora, horaActual, resumen, duracion, form) => {
    rejilla.textContent = "";
    franjas.forEach((franja) => {
      const nodo = document.createElement(franja.ocupada ? "span" : "button");
      nodo.type = "button";
      nodo.className = franja.ocupada ? "slot slot-ocupado" : "slot slot-libre";
      nodo.textContent = `${aHora(franja.inicio)} – ${aHora(franja.fin)}`;
      if (franja.ocupada) {
        nodo.setAttribute("aria-disabled", "true");
      } else {
        nodo.setAttribute("aria-pressed", String(aHora(franja.inicio) === horaActual));
        if (aHora(franja.inicio) === horaActual) {
          nodo.classList.add("slot-seleccionado");
        }
        nodo.addEventListener("click", () => {
          campoHora.value = aHora(franja.inicio);
          rejilla.querySelectorAll(".slot-libre").forEach((boton) => {
            boton.classList.remove("slot-seleccionado");
            boton.setAttribute("aria-pressed", "false");
          });
          nodo.classList.add("slot-seleccionado");
          nodo.setAttribute("aria-pressed", "true");
          actualizarResumen(resumen, campoHora, duracion, form);
        });
      }
      rejilla.appendChild(nodo);
    });
  };

  const actualizarResumen = (resumen, campoHora, duracion, form) => {
    const fecha = form.querySelector('input[name="fecha"]');
    if (!campoHora.value || !fecha || !fecha.value) {
      resumen.hidden = true;
      resumen.textContent = "";
      return;
    }
    const nombre = nombreResponsable(form);
    const partes = [
      formatearFecha(fecha.value),
      `${campoHora.value} – ${aHora(aMinutos(campoHora.value) + duracion)}`,
      `${duracion} min`,
    ];
    if (nombre) {
      partes.push(nombre);
    }
    resumen.textContent = partes.join(" · ");
    resumen.hidden = false;
  };

  document.querySelectorAll("[data-disponibilidad]").forEach((panel) => {
    const form = panel.closest("form");
    if (!form) {
      return;
    }
    const rejilla = panel.querySelector("[data-disponibilidad-grid]");
    const resumen = panel.querySelector("[data-disponibilidad-resumen]");
    const aviso = panel.querySelector("[data-disponibilidad-aviso]");
    const responsables = form.querySelectorAll('input[name="responsable_id"]');
    const duraciones = form.querySelectorAll('input[name="duracion"]');
    const campoFecha = form.querySelector('input[name="fecha"]');
    const campoHora = form.querySelector('input[name="hora"]');
    const campoCita = form.querySelector('input[name="cita_id"]');
    if (!rejilla || !campoFecha || !campoHora || !resumen) {
      return;
    }

    const duracionElegida = () => {
      const elegida = Array.from(duraciones).find((radio) => radio.checked);
      return elegida ? Number(elegida.value) : 30;
    };

    // Vacía la rejilla para no dejar visible la disponibilidad de un responsable o
    // fecha anterior mientras se consulta o cuando la consulta falla (F-1).
    const vaciar = () => {
      rejilla.textContent = "";
    };

    let controlador = null;

    const refrescar = () => {
      const elegido = Array.from(responsables).find((radio) => radio.checked);
      const duracion = duracionElegida();
      if (!elegido || !campoFecha.value) {
        if (controlador) {
          controlador.abort();
          controlador = null;
        }
        panel.hidden = true;
        aviso.hidden = true;
        vaciar();
        return;
      }
      if (esFinDeSemana(campoFecha.value)) {
        if (controlador) {
          controlador.abort();
          controlador = null;
        }
        panel.hidden = false;
        // Fija el texto en cada rama: un envio bloqueado antes pudo haber dejado
        // aqui "Elige un horario antes de guardar." y hay que restaurar el aviso
        // que exige AC-1 para fines de semana (F-2).
        aviso.textContent = "Solo de lunes a viernes";
        aviso.hidden = false;
        vaciar();
        campoHora.value = "";
        actualizarResumen(resumen, campoHora, duracion, form);
        return;
      }
      aviso.hidden = true;
      // Descarta la consulta anterior: evita que una respuesta obsoleta pinte la
      // disponibilidad de otro responsable/fecha cuando el usuario cambia rápido (F-2).
      if (controlador) {
        controlador.abort();
      }
      controlador = new AbortController();
      const parametros = new URLSearchParams({
        responsable_id: elegido.value,
        fecha: campoFecha.value,
      });
      if (campoCita && campoCita.value) {
        parametros.set("excluir_cita_id", campoCita.value);
      }
      vaciar();
      panel.hidden = true;
      fetch(`/agenda/disponibilidad?${parametros.toString()}`, {
        headers: { Accept: "application/json" },
        signal: controlador.signal,
      })
        .then((respuesta) => {
          if (!respuesta.ok) {
            throw new Error("disponibilidad-no-disponible");
          }
          return respuesta.json();
        })
        .then((datos) => {
          controlador = null;
          const franjas = marcarOcupadas(franjasDelDia(duracion), datos.ocupados);
          const horaActual = campoHora.value;
          // Si la hora elegida ya no es valida con el nuevo responsable/duracion/fecha,
          // se limpia; si sigue libre, se conserva y se vuelve a marcar activa.
          const sigueValida = franjas.some(
            (franja) => !franja.ocupada && aHora(franja.inicio) === horaActual,
          );
          if (horaActual && !sigueValida) {
            campoHora.value = "";
          }
          pintar(rejilla, franjas, campoHora, campoHora.value, resumen, duracion, form);
          actualizarResumen(resumen, campoHora, duracion, form);
          panel.hidden = false;
        })
        .catch((error) => {
          if (error && error.name === "AbortError") {
            return;
          }
          controlador = null;
          panel.hidden = true;
          vaciar();
        });
    };

    responsables.forEach((radio) => radio.addEventListener("change", refrescar));
    duraciones.forEach((radio) => radio.addEventListener("change", refrescar));
    campoFecha.addEventListener("change", refrescar);
    campoFecha.addEventListener("input", refrescar);

    // Sin horario elegido no se envia el formulario: se muestra un aviso claro en
    // lugar de dejar que el servidor rechace la peticion (AC-1).
    form.addEventListener("submit", (event) => {
      if (panel.hidden) {
        return;
      }
      if (!campoHora.value) {
        event.preventDefault();
        aviso.textContent = "Elige un horario antes de guardar.";
        aviso.hidden = false;
        panel.hidden = false;
        const primerLibre = rejilla.querySelector(".slot-libre");
        if (primerLibre) {
          primerLibre.focus();
        }
      }
    });

    // Inicializa el panel una vez al cargar (F-1). En «Reagendar» responsable,
    // duracion, fecha y hora ya vienen precargados desde el servidor y no se dispara
    // ningun evento change/input, de modo que sin esta llamada la grilla quedaria
    // oculta y la hora actual no se marcaria activa con excluir_cita_id. En «Agendar»
    // sin precarga, refrescar() deja el panel oculto tal como viene en la plantilla.
    refrescar();
  });
})();
