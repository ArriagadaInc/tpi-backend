// Calendario y selector de hora propios para computador, con el estilo de los del celular.
// En pantallas táctiles no hace nada: ahí se usa el selector del teléfono.
(() => {
  if (!window.matchMedia("(pointer: fine)").matches) {
    return;
  }

  const MESES = [
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
  ];
  const DIAS = ["Lu", "Ma", "Mi", "Ju", "Vi", "Sá", "Do"];
  const CAMPOS = 'input[type="date"], input[type="time"]';
  let ventana = null;
  let campo = null;

  const dos = (numero) => String(numero).padStart(2, "0");
  const aTexto = (anio, mes, dia) => `${anio}-${dos(mes + 1)}-${dos(dia)}`;
  const aFecha = (texto) => {
    const partes = /^(\d{4})-(\d{2})-(\d{2})$/.exec(texto || "");
    return partes ? new Date(Number(partes[1]), Number(partes[2]) - 1, Number(partes[3])) : null;
  };

  function crear(etiqueta, clase, texto) {
    const nodo = document.createElement(etiqueta);
    nodo.className = clase;
    if (texto !== undefined) {
      nodo.textContent = texto;
    }
    return nodo;
  }

  function boton(clase, texto, alPulsar, nombre) {
    const nodo = crear("button", clase, texto);
    nodo.type = "button";
    if (nombre) {
      nodo.setAttribute("aria-label", nombre);
    }
    nodo.addEventListener("click", alPulsar);
    return nodo;
  }

  function fijar(valor) {
    campo.value = valor;
    campo.dispatchEvent(new Event("input", { bubbles: true }));
    campo.dispatchEvent(new Event("change", { bubbles: true }));
  }

  function cerrar(volverAlCampo) {
    if (!ventana) {
      return;
    }
    ventana.remove();
    ventana = null;
    const anterior = campo;
    campo = null;
    if (volverAlCampo) {
      anterior.focus();
    }
  }

  function ubicar() {
    const caja = campo.getBoundingClientRect();
    const alto = ventana.offsetHeight;
    const ancho = ventana.offsetWidth;
    let arriba = caja.bottom + 8;
    if (arriba + alto > window.innerHeight) {
      arriba = Math.max(8, caja.top - alto - 8);
    }
    ventana.style.top = `${arriba}px`;
    ventana.style.left = `${Math.max(8, Math.min(caja.left, window.innerWidth - ancho - 8))}px`;
  }

  // Columna que gira, como la del teléfono: el valor elegido queda al centro.
  function rueda(nombre, opciones, elegido, alElegir) {
    const columna = crear("div", "picker-wheel");
    columna.setAttribute("role", "listbox");
    columna.setAttribute("aria-label", nombre);
    columna.tabIndex = 0;
    let actual = Math.max(0, opciones.findIndex((o) => String(o.valor) === String(elegido)));

    const marcar = () => {
      Array.from(columna.children).forEach((hijo, i) => {
        hijo.setAttribute("aria-selected", String(i === actual));
      });
    };
    const alto = () => columna.firstElementChild.offsetHeight;
    const elegir = (indice, desplazar) => {
      const nuevo = Math.max(0, Math.min(opciones.length - 1, indice));
      const cambio = nuevo !== actual;
      actual = nuevo;
      marcar();
      if (desplazar) {
        columna.scrollTo({ top: actual * alto() });
      }
      if (cambio) {
        alElegir(opciones[actual].valor);
      }
    };

    opciones.forEach((opcion, i) => {
      const nodo = boton("picker-wheel-item", opcion.texto, () => elegir(i, true));
      nodo.setAttribute("role", "option");
      nodo.tabIndex = -1;
      columna.append(nodo);
    });
    let espera = 0;
    columna.addEventListener("scroll", () => {
      window.clearTimeout(espera);
      espera = window.setTimeout(() => elegir(Math.round(columna.scrollTop / alto()), false), 90);
    });
    columna.addEventListener("keydown", (event) => {
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        elegir(actual + (event.key === "ArrowDown" ? 1 : -1), true);
      }
    });
    window.requestAnimationFrame(() => {
      marcar();
      columna.scrollTop = actual * alto();
    });
    return columna;
  }

  function fueraDeRango(texto, fecha) {
    const finDeSemana = fecha.getDay() === 0 || fecha.getDay() === 6;
    return (
      (campo.min && texto < campo.min) ||
      (campo.max && texto > campo.max) ||
      (campo.hasAttribute("data-dias-habiles") && finDeSemana)
    );
  }

  function verMes(anio, mes) {
    const hoy = new Date();
    const elegido = campo.value;
    const cabecera = crear("div", "picker-head");
    const titulo = boton("picker-title", `${MESES[mes]} ${anio}`, () => verMeses(anio, mes), "Cambiar mes y año");
    const pasos = crear("div", "picker-steps");
    const mover = (salto) => {
      const otro = new Date(anio, mes + salto, 1);
      verMes(otro.getFullYear(), otro.getMonth());
    };
    pasos.append(
      boton("picker-step", "‹", () => mover(-1), "Mes anterior"),
      boton("picker-step", "›", () => mover(1), "Mes siguiente"),
    );
    cabecera.append(titulo, pasos);

    const rejilla = crear("div", "picker-grid");
    DIAS.forEach((dia) => rejilla.append(crear("span", "picker-weekday", dia)));
    const vacios = (new Date(anio, mes, 1).getDay() + 6) % 7;
    for (let i = 0; i < vacios; i += 1) {
      rejilla.append(crear("span", "picker-blank"));
    }
    const largo = new Date(anio, mes + 1, 0).getDate();
    for (let dia = 1; dia <= largo; dia += 1) {
      const texto = aTexto(anio, mes, dia);
      const nodo = boton("picker-day", String(dia), () => {
        fijar(texto);
        cerrar(true);
      });
      nodo.dataset.fecha = texto;
      nodo.disabled = fueraDeRango(texto, new Date(anio, mes, dia));
      if (texto === aTexto(hoy.getFullYear(), hoy.getMonth(), hoy.getDate())) {
        nodo.classList.add("is-today");
      }
      if (texto === elegido) {
        nodo.classList.add("is-selected");
        nodo.setAttribute("aria-current", "date");
      }
      rejilla.append(nodo);
    }

    const pie = crear("div", "picker-foot");
    pie.append(
      boton("picker-action", "Borrar", () => {
        fijar("");
        cerrar(true);
      }),
      boton("picker-action", "Hoy", () => {
        const texto = aTexto(hoy.getFullYear(), hoy.getMonth(), hoy.getDate());
        if (fueraDeRango(texto, hoy)) {
          verMes(hoy.getFullYear(), hoy.getMonth());
          return;
        }
        fijar(texto);
        cerrar(true);
      }),
    );
    ventana.replaceChildren(cabecera, rejilla, pie);
    ubicar();
  }

  function verMeses(anio, mes) {
    let anioNuevo = anio;
    let mesNuevo = mes;
    const actual = new Date().getFullYear();
    const desde = campo.min ? Number(campo.min.slice(0, 4)) : actual - 110;
    const hasta = campo.max ? Number(campo.max.slice(0, 4)) : actual + 5;
    const cabecera = crear("div", "picker-head");
    cabecera.append(
      boton("picker-title is-open", "Mes y año", () => verMes(anioNuevo, mesNuevo), "Volver al calendario"),
    );
    const ruedas = crear("div", "picker-wheels");
    ruedas.append(
      rueda("Mes", MESES.map((texto, valor) => ({ texto, valor })), mes, (valor) => {
        mesNuevo = valor;
      }),
      rueda(
        "Año",
        Array.from({ length: hasta - desde + 1 }, (_, i) => ({ texto: String(desde + i), valor: desde + i })),
        anio,
        (valor) => {
          anioNuevo = valor;
        },
      ),
    );
    const pie = crear("div", "picker-foot");
    pie.append(crear("span", "picker-spacer"), boton("picker-action", "Listo", () => verMes(anioNuevo, mesNuevo)));
    ventana.replaceChildren(cabecera, ruedas, pie);
    ubicar();
  }

  function verHora() {
    const minutosDe = (texto, porDefecto) => {
      const partes = /^(\d{2}):(\d{2})/.exec(texto || "");
      return partes ? Number(partes[1]) * 60 + Number(partes[2]) : porDefecto;
    };
    const desde = minutosDe(campo.min, 0);
    const hasta = minutosDe(campo.max, 23 * 60 + 59);
    const paso = Math.max(1, Math.round(Number(campo.step || 60) / 60));
    const posibles = [];
    for (let total = desde; total <= hasta; total += paso) {
      posibles.push(total);
    }
    let total = minutosDe(campo.value, posibles[0]);
    let hora = Math.floor(total / 60);
    let minuto = total % 60;
    const horas = [...new Set(posibles.map((t) => Math.floor(t / 60)))];
    const minutos = [...new Set(posibles.map((t) => t % 60))];

    const aplicar = () => {
      total = hora * 60 + minuto;
      if (!posibles.includes(total)) {
        total = posibles.reduce((a, b) => (Math.abs(b - total) < Math.abs(a - total) ? b : a));
      }
      fijar(`${dos(Math.floor(total / 60))}:${dos(total % 60)}`);
    };

    const cabecera = crear("div", "picker-head");
    cabecera.append(crear("span", "picker-label", "Hora"));
    const ruedas = crear("div", "picker-wheels");
    ruedas.append(
      rueda("Hora", horas.map((h) => ({ texto: dos(h), valor: h })), hora, (valor) => {
        hora = valor;
        aplicar();
      }),
      rueda("Minutos", minutos.map((m) => ({ texto: dos(m), valor: m })), minuto, (valor) => {
        minuto = valor;
        aplicar();
      }),
    );
    const pie = crear("div", "picker-foot");
    pie.append(
      crear("span", "picker-spacer"),
      boton("picker-action", "Listo", () => {
        aplicar();
        cerrar(true);
      }),
    );
    ventana.replaceChildren(cabecera, ruedas, pie);
    ubicar();
  }

  function abrir(entrada, conTeclado) {
    if (campo === entrada) {
      return;
    }
    cerrar(false);
    campo = entrada;
    ventana = crear("div", "picker");
    ventana.setAttribute("role", "dialog");
    ventana.setAttribute("aria-label", entrada.type === "date" ? "Elegir fecha" : "Elegir hora");
    // Lo que se pulsa dentro no debe contar como pulsar fuera.
    ventana.addEventListener("click", (event) => event.stopPropagation());
    document.body.append(ventana);
    if (entrada.type === "date") {
      const base = aFecha(entrada.value) || aFecha(entrada.max) || new Date();
      verMes(base.getFullYear(), base.getMonth());
    } else {
      verHora();
    }
    if (conTeclado) {
      // Con teclado, el foco entra al selector para moverse con Tab.
      const inicio = [".is-selected", ".is-today:enabled", ".picker-day:enabled", ".picker-wheel"]
        .map((selector) => ventana.querySelector(selector))
        .find(Boolean);
      inicio?.focus();
    }
  }

  document.addEventListener("click", (event) => {
    const entrada = event.target.closest?.(CAMPOS);
    if (entrada && !entrada.disabled && !entrada.readOnly) {
      event.preventDefault();
      abrir(entrada);
      return;
    }
    cerrar(false);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      cerrar(true);
      return;
    }
    const entrada = event.target.closest?.(CAMPOS);
    if (entrada && (event.key === " " || event.key === "F4" || (event.altKey && event.key === "ArrowDown"))) {
      event.preventDefault();
      abrir(entrada, true);
    }
  });
  // Si el foco se va a otra parte de la página, el selector se cierra.
  document.addEventListener("focusin", (event) => {
    if (ventana && event.target !== campo && !ventana.contains(event.target)) {
      cerrar(false);
    }
  });
  window.addEventListener("resize", () => cerrar(false));
  window.addEventListener(
    "scroll",
    (event) => {
      if (ventana && !ventana.contains(event.target)) {
        ubicar();
      }
    },
    true,
  );
})();
