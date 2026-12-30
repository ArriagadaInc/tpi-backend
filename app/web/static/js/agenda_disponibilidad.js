// Disponibilidad del responsable dentro del formulario de agendar/reagendar
// (CRM-PROD-AJUSTES-B-1 AC-3). Sin scripts en linea ni estilos en linea: este
// archivo se carga con defer y versioned_static desde base.html.
(() => {
  const HORA_INI = 9;
  const HORA_FIN = 19;

  const dos = (numero) => String(numero).padStart(2, "0");
  const aHora = (minutos) => `${dos(Math.floor(minutos / 60))}:${dos(minutos % 60)}`;
  const aMinutos = (hhmm) => {
    const partes = /^(\d{2}):(\d{2})$/.exec(hhmm || "");
    if (!partes) {
      return null;
    }
    return Number(partes[1]) * 60 + Number(partes[2]);
  };

  const franjasDelDia = () => {
    const franjas = [];
    for (let minuto = HORA_INI * 60; minuto < HORA_FIN * 60; minuto += 15) {
      franjas.push({ inicio: minuto, fin: minuto + 15 });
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

  const pintar = (rejilla, franjas, campoHora) => {
    rejilla.textContent = "";
    franjas.forEach((franja) => {
      const nodo = document.createElement(franja.ocupada ? "span" : "button");
      nodo.type = "button";
      nodo.className = franja.ocupada ? "slot slot-ocupado" : "slot slot-libre";
      nodo.textContent = `${aHora(franja.inicio)} – ${aHora(franja.fin)}`;
      if (franja.ocupada) {
        nodo.setAttribute("aria-disabled", "true");
      } else {
        nodo.addEventListener("click", () => {
          campoHora.value = aHora(franja.inicio);
        });
      }
      rejilla.appendChild(nodo);
    });
  };

  document.querySelectorAll("[data-disponibilidad]").forEach((panel) => {
    const form = panel.closest("form");
    if (!form) {
      return;
    }
    const rejilla = panel.querySelector("[data-disponibilidad-grid]");
    const responsables = form.querySelectorAll('input[name="responsable_id"]');
    const campoFecha = form.querySelector('input[name="fecha"]');
    const campoHora = form.querySelector('input[name="hora"]');
    const campoCita = form.querySelector('input[name="cita_id"]');
    if (!rejilla || !campoFecha || !campoHora) {
      return;
    }

    // Vacía la rejilla para no dejar visible la disponibilidad de un responsable o
    // fecha anterior mientras se consulta o cuando la consulta falla (F-1).
    const vaciar = () => {
      rejilla.textContent = "";
    };

    let controlador = null;

    const refrescar = () => {
      const elegido = Array.from(responsables).find((radio) => radio.checked);
      if (!elegido || !campoFecha.value) {
        if (controlador) {
          controlador.abort();
          controlador = null;
        }
        panel.hidden = true;
        vaciar();
        return;
      }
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
          pintar(rejilla, marcarOcupadas(franjasDelDia(), datos.ocupados), campoHora);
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
    campoFecha.addEventListener("change", refrescar);
    campoFecha.addEventListener("input", refrescar);
  });
})();
