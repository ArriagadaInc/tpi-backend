"""Rutas web del simulador de renta vitalicia (SIM-RV-V1, una sola página).

GET muestra el formulario (Datos de la simulación y Grupo familiar) junto al panel de resultado,
precargado con el sexo y la fecha de nacimiento del lead. POST despacha por ``intent``:

- ``simular``: valida todo y calcula el resultado en el servidor, mostrándolo en el panel de
  resultado de la misma página (con lo ingresado conservado) sin persistir ni auditar nada (AC-4).
- ``descargar_pdf`` (también el valor por defecto, sin ``intent``): valida todo, genera el PDF
  efímero en memoria y registra el evento append-only de auditoría (AC-9, AC-11).

Cualquier otro valor de ``intent`` (un formulario viejo o manipulado) se trata como ``simular``:
nunca genera PDF ni auditoría.

La autorización es server-side y fail-closed: solo ``executive`` y los superusuarios ``ceo``/``cto``
pueden simular; el resto recibe 403 real (el anónimo conserva el flujo canónico de login). La
entrega es en memoria y no persiste entradas ni resultados; la única escritura es el evento
append-only de auditoría. El servidor es la fuente de verdad: toda validación (rangos, edades, CSRF,
autorización 403 y 404) y todo cálculo ocurren en el servidor; la interfaz solo guía.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from math import isfinite
from typing import Any, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse, Response
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator
from starlette.concurrency import run_in_threadpool

from app.auth.models import AuthenticatedUser, is_superuser
from app.models.solicitud import (
    ConsentimientosData,
    PersonaData,
    RegistrarSolicitudRequest,
    SolicitudData,
)
from app.services.estudio_pension_service import EstudioPensionError, EstudioPensionService
from app.services.simulador_service import (
    CRM_TZ,
    CondicionesEstudio,
    Escenario,
    EstudioInvalidoError,
    FilaEstudioPDF,
    SimulacionInvalidaError,
    SimuladorService,
    _anios,
    _edad_anios,
    clasificar_escenario,
    clasificar_fila_estudio,
    codigo_verificacion,
    datos_fijos_desde,
    generar_pdf,
    generar_pdf_estudio,
    huella_datos_fijos,
    parse_estudio,
    recalcular_estudio,
)
from app.simulador_pension import Hijo, Persona, Resultado
from app.web.dependencies import resolve_estudio_pension_service
from app.web.routes.leads import (
    _can_view_executive_dashboard,
    _get_csrf_token,
    _pop_flash,
    _require_web_user,
    _resolve_service,
    _set_flash,
    _validate_csrf_token,
)

router = APIRouter()

_NO_AUTORIZADO = "No autorizado"

# Mensajes del estudio de pensión (AC-1..AC-13).
_ESTUDIO_INVALIDO = (
    "El estudio de pensión no es válido. Usa «Limpiar estudio» para empezar uno nuevo."
)
_ESTUDIO_DATOS_FIJOS = (
    "Los datos del cliente, el grupo familiar, el saldo y el valor UF no se pueden cambiar "
    "con un estudio en curso. Usa «Limpiar estudio» para empezar uno nuevo."
)
_ESTUDIO_LIMITE = (
    "Un estudio de pensión admite hasta 10 simulaciones. Elimina una o usa «Limpiar estudio»."
)
_ESTUDIO_DUPLICADA = "Esa simulación ya está en el estudio de pensión."
_ESTUDIO_RVD = (
    "La renta temporal con renta vitalicia diferida no se puede agregar al estudio de pensión."
)
_ESTUDIO_FILA_INEXISTENTE = "La simulación que intentas eliminar no existe en el estudio."
_ESTUDIO_VACIO_GUARDAR = "Agrega al menos una simulación al estudio de pensión antes de guardarlo."
_ESTUDIO_NO_ENCONTRADO = "No encontramos el estudio de pensión solicitado."
_ESTUDIO_INVALIDO_GUARDADO = "Este estudio guardado ya no es válido con las reglas actuales."
_ESTUDIO_GUARDADO_OK = "Estudio de pensión guardado."
_ESTUDIO_ELIMINADO_OK = "Estudio de pensión eliminado."

# AC-13: tope razonable para el valor UF opcional (equivalente en pesos en el PDF). La UF ronda
# los 38.000 CLP; este tope descarta valores absurdos/infinitos sin restringir un uso legítimo.
VALOR_UF_MAX = 1_000_000.0

# Tasa de venta de relleno para los intents del estudio que no la usan (eliminar, limpiar,
# guardar y la descarga del estudio). La tasa no es un dato fijo (AC-3) y cada fila guarda la
# suya; este valor solo permite validar el resto del formulario sin exigir la tasa.
_TASA_INNECESARIA = 4.7

_TIPOS_PENSION = (("vejez_edad", "Vejez edad"),)

_SEXO_LABEL = {"H": "Masculino", "M": "Femenino"}
_INVALIDEZ_LABEL = {"no": "No inválido", "parcial": "Inválido parcial", "total": "Inválido total"}
_RELACION_LABEL = {True: "Común", False: "No común"}

# Intercambio de separadores de miles/decimales al formato es-CL (punto de miles, coma decimal).
_SWAP = str.maketrans({",": ".", ".": ","})


class ConyugeForm(BaseModel):
    sexo: Literal["H", "M"]
    nacimiento: date
    invalidez: Literal["no", "parcial", "total"] = "no"

    @model_validator(mode="after")
    def _rechazar_conyuge_invalido(self) -> ConyugeForm:
        """La V1 no valida un cónyuge inválido (pendiente #8): se rechaza con mensaje claro."""
        if self.invalidez != "no":
            raise ValueError("Un cónyuge inválido no es un escenario soportado por el simulador.")
        return self


class HijoForm(BaseModel):
    sexo: Literal["H", "M"]
    nacimiento: date
    comun: bool = False
    invalidez: Literal["no", "parcial", "total"] = "no"


class SimuladorForm(BaseModel):
    """Validación del borde web (AC-13): tipos y rangos con mensajes claros en español."""

    saldo_uf: float
    tasa_venta_pct: float
    valor_uf: float | None = None
    conyuge: ConyugeForm | None = None
    hijos: list[HijoForm] = Field(default_factory=list, max_length=4)
    meses_garantizados: int = 0
    meses_aumento_temporal: int = 0
    porcentaje_aumento_temporal: float = 0.0
    anios_diferidos: int = 0
    porcentaje_rvd: float = 100.0
    tipo_pension: Literal["vejez_edad"] = "vejez_edad"

    @field_validator("saldo_uf")
    @classmethod
    def _saldo_valido(cls, v: float) -> float:
        if not 500 <= v <= 100_000:
            raise ValueError("El saldo en UF debe estar entre 500 y 100.000.")
        return v

    @field_validator("tasa_venta_pct")
    @classmethod
    def _tasa_valida(cls, v: float) -> float:
        if not 0.5 <= v <= 8:
            raise ValueError("La tasa de venta debe estar entre 0,5% y 8%.")
        return v

    @field_validator("valor_uf")
    @classmethod
    def _valor_uf_valido(cls, v: float | None) -> float | None:
        if v is None:
            return v
        if not isfinite(v) or v <= 0:
            raise ValueError("El valor UF debe ser un número finito mayor que cero.")
        if v > VALOR_UF_MAX:
            raise ValueError(f"El valor UF no puede superar {VALOR_UF_MAX:,.0f}.".replace(",", "."))
        return v

    @field_validator("meses_garantizados")
    @classmethod
    def _garantia_valida(cls, v: int) -> int:
        if not 0 <= v <= 480:
            raise ValueError("Los meses de garantía deben estar entre 0 y 480.")
        return v

    @field_validator("meses_aumento_temporal")
    @classmethod
    def _meses_aumento_validos(cls, v: int) -> int:
        if not 0 <= v <= 600:
            raise ValueError("Los meses de aumento temporal deben estar entre 0 y 600.")
        return v

    @field_validator("porcentaje_aumento_temporal")
    @classmethod
    def _aumento_valido(cls, v: float) -> float:
        if not 0 <= v <= 100:
            raise ValueError("El porcentaje de aumento temporal debe estar entre 0 y 100.")
        return v

    @field_validator("anios_diferidos")
    @classmethod
    def _diferimiento_valido(cls, v: int) -> int:
        if not 0 <= v <= 10:
            raise ValueError("Los años de diferimiento deben estar entre 0 y 10.")
        return v

    @field_validator("porcentaje_rvd")
    @classmethod
    def _rvd_valido(cls, v: float) -> float:
        if v == 100 or v == 50:
            return v
        if 51 <= v <= 99 and v.is_integer():
            return v
        raise ValueError("La relación RVD/RT debe ser 100, 50 o un entero entre 51 y 99.")

    @model_validator(mode="after")
    def _rangos_por_escenario(self) -> SimuladorForm:
        """Rangos validados por escenario (matriz §4): saldo mínimo en renta temporal y tasa
        máxima en renta inmediata. No altera la lógica numérica del motor."""
        if self.anios_diferidos > 0:  # renta temporal
            if self.saldo_uf < 1_000:
                raise ValueError("En renta temporal el saldo en UF debe ser de al menos 1.000.")
        elif self.tasa_venta_pct > 7.5:  # renta inmediata
            raise ValueError(
                "En renta inmediata la tasa de venta debe ser de hasta 7,5% (8% solo en renta temporal)."
            )
        return self


def _fmt_uf(valor: float) -> str:
    """Formato es-CL de montos en UF: punto de miles y coma decimal, 2 decimales."""
    return f"{valor:,.2f}".translate(_SWAP)


def _sexo_desde_genero(genero: Any) -> Literal["H", "M"] | None:
    if genero in ("Masculino", "MASCULINO", "H"):
        return "H"
    if genero in ("Femenino", "FEMENINO", "M"):
        return "M"
    return None


def _fecha_desde_valor(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


def _sexo_label(sexo: Literal["H", "M"] | None) -> str:
    return _SEXO_LABEL.get(sexo, "") if sexo else ""


def _causante_desde_lead(lead: dict[str, Any]) -> Persona:
    sexo = _sexo_desde_genero(lead.get("genero"))
    nacimiento = _fecha_desde_valor(lead.get("fecha_nacimiento"))
    if sexo is None or nacimiento is None:
        raise SimulacionInvalidaError(
            "El lead no tiene sexo o fecha de nacimiento disponibles para simular."
        )
    return Persona(sexo=sexo, nacimiento=nacimiento)


class SinLeadClienteForm(BaseModel):
    """Datos del cliente de la calculadora sin lead (AC-3): nombre opcional y causante a mano.

    El sexo y la fecha de nacimiento son obligatorios; el nombre es opcional (solo aparece en el
    PDF y en la página de respuesta, nunca en la auditoría ni en la URL). Los mensajes de error
    son claros y en español.
    """

    nombre_cliente: str | None = None
    causante_sexo: Literal["H", "M"]
    causante_nacimiento: date

    @field_validator("nombre_cliente", mode="before")
    @classmethod
    def _coerce_nombre(cls, v: Any) -> str | None:
        if v is None:
            return None
        return str(v).strip() or None

    @field_validator("nombre_cliente")
    @classmethod
    def _nombre_valido(cls, v: str | None) -> str | None:
        if v is not None and len(v) > 120:
            raise ValueError("El nombre del cliente no puede superar 120 caracteres.")
        return v

    @field_validator("causante_sexo", mode="before")
    @classmethod
    def _sexo_valido(cls, v: Any) -> Any:
        valor = str(v or "").strip()
        if valor not in ("H", "M"):
            raise ValueError("Debes indicar el sexo del cliente (H o M).")
        return valor

    @field_validator("causante_nacimiento", mode="before")
    @classmethod
    def _nacimiento_valido(cls, v: Any) -> date:
        fecha = _fecha_desde_valor(v)
        if fecha is None:
            raise ValueError("Debes indicar la fecha de nacimiento del cliente.")
        return fecha


def _parse_sin_lead_cliente_form(raw: Mapping[str, Any]) -> SinLeadClienteForm:
    return SinLeadClienteForm.model_validate(
        {
            "nombre_cliente": raw.get("nombre_cliente") or None,
            "causante_sexo": raw.get("causante_sexo") or "",
            "causante_nacimiento": raw.get("causante_nacimiento") or "",
        }
    )


def _causante_desde_cliente(cliente: SinLeadClienteForm) -> Persona:
    return Persona(sexo=cliente.causante_sexo, nacimiento=cliente.causante_nacimiento)


def _simulacion_filename(now: datetime) -> str:
    """Nombre de descarga predecible fecha/hora, sin PII (AC-9)."""
    return f"simulacion_rv_{now.strftime('%Y%m%d_%H%M%S')}.pdf"


def _parse_simulador_form(raw: Mapping[str, Any], *, tasa_opcional: bool = False) -> SimuladorForm:
    tasa = raw.get("tasa_venta_pct")
    if tasa_opcional and (tasa is None or str(tasa).strip() == ""):
        tasa = _TASA_INNECESARIA
    data: dict[str, Any] = {
        "saldo_uf": raw.get("saldo_uf"),
        "tasa_venta_pct": tasa,
        "valor_uf": raw.get("valor_uf") or None,
        "meses_garantizados": raw.get("meses_garantizados") or 0,
        "meses_aumento_temporal": raw.get("meses_aumento_temporal") or 0,
        "porcentaje_aumento_temporal": raw.get("porcentaje_aumento_temporal") or 0,
        "anios_diferidos": raw.get("anios_diferidos") or 0,
        "porcentaje_rvd": raw.get("porcentaje_rvd") or 100.0,
        "tipo_pension": raw.get("tipo_pension") or "vejez_edad",
    }

    conyuge_sexo = str(raw.get("conyuge_sexo") or "").strip()
    conyuge_nacimiento = str(raw.get("conyuge_nacimiento") or "").strip()
    if conyuge_sexo or conyuge_nacimiento:
        data["conyuge"] = {
            "sexo": conyuge_sexo,
            "nacimiento": conyuge_nacimiento,
            "invalidez": str(raw.get("conyuge_invalidez") or "no").strip() or "no",
        }

    hijos: list[dict[str, Any]] = []
    for i in range(1, 5):
        sexo = str(raw.get(f"hijo_sexo_{i}") or "").strip()
        nacimiento = str(raw.get(f"hijo_nacimiento_{i}") or "").strip()
        if not sexo and not nacimiento:
            continue
        comun_raw = str(raw.get(f"hijo_comun_{i}") or "").strip().casefold()
        hijos.append(
            {
                "sexo": sexo,
                "nacimiento": nacimiento,
                "comun": comun_raw in {"1", "true", "on", "si", "sí", "yes"},
                "invalidez": str(raw.get(f"hijo_invalidez_{i}") or "no").strip() or "no",
            }
        )
    data["hijos"] = hijos
    return SimuladorForm(**data)


def _familia_desde(
    lead: dict[str, Any] | None,
    form_values: Mapping[str, Any] | None,
    fecha_simulacion: date,
    *,
    sin_lead: bool = False,
) -> list[dict[str, Any]]:
    """Grupo familiar para la tabla (causante primero, luego cónyuge e hijos), leniente.

    Se construye desde el lead (causante) y desde los valores crudos del formulario (cónyuge e
    hijos), sin validar: sirve para mostrar la tabla tal como el usuario la
    dejó. El servidor valida por separado con ``SimuladorForm`` y ``SimuladorService.simular``.
    En el flujo sin lead el causante se toma de los campos ``causante_sexo`` y
    ``causante_nacimiento`` del formulario (nunca del lead, que no existe).
    """
    filas: list[dict[str, Any]] = []
    fv = form_values or {}

    if sin_lead:
        causante_sexo = _sexo_desde_genero(str(fv.get("causante_sexo") or "").strip())
        causante_nacimiento = _fecha_desde_valor(fv.get("causante_nacimiento"))
    else:
        causante_sexo = _sexo_desde_genero(lead.get("genero")) if lead else None
        causante_nacimiento = _fecha_desde_valor(lead.get("fecha_nacimiento")) if lead else None
    filas.append(
        {
            "rol": "causante",
            "parentesco": "Causante",
            "sexo": causante_sexo,
            "sexo_label": _sexo_label(causante_sexo),
            "nacimiento": causante_nacimiento,
            "nacimiento_label": (
                causante_nacimiento.strftime("%d/%m/%Y") if causante_nacimiento else ""
            ),
            "edad": (
                _edad_anios(causante_nacimiento, fecha_simulacion) if causante_nacimiento else None
            ),
            "invalidez": None,
            "invalidez_label": "",
            "relacion_label": "",
        }
    )

    conyuge_sexo = str(fv.get("conyuge_sexo") or "").strip()
    conyuge_nacimiento = _fecha_desde_valor(fv.get("conyuge_nacimiento"))
    if conyuge_sexo or conyuge_nacimiento:
        conyuge_sexo_t = _sexo_desde_genero(conyuge_sexo) if conyuge_sexo else None
        filas.append(
            {
                "rol": "conyuge",
                "parentesco": "Cónyuge",
                "sexo": conyuge_sexo_t,
                "sexo_label": _sexo_label(conyuge_sexo_t),
                "nacimiento": conyuge_nacimiento,
                "nacimiento_label": (
                    conyuge_nacimiento.strftime("%d/%m/%Y") if conyuge_nacimiento else ""
                ),
                "edad": (
                    _edad_anios(conyuge_nacimiento, fecha_simulacion)
                    if conyuge_nacimiento
                    else None
                ),
                "invalidez": str(fv.get("conyuge_invalidez") or "no").strip() or "no",
                "invalidez_label": _INVALIDEZ_LABEL.get(
                    str(fv.get("conyuge_invalidez") or "no").strip() or "no", ""
                ),
                "relacion_label": "",
            }
        )

    for i in range(1, 5):
        sexo = str(fv.get(f"hijo_sexo_{i}") or "").strip()
        nacimiento = _fecha_desde_valor(fv.get(f"hijo_nacimiento_{i}"))
        if not sexo and not nacimiento:
            continue
        sexo_t = _sexo_desde_genero(sexo) if sexo else None
        comun_raw = str(fv.get(f"hijo_comun_{i}") or "").strip().casefold()
        comun = comun_raw in {"1", "true", "on", "si", "sí", "yes"}
        invalidez = str(fv.get(f"hijo_invalidez_{i}") or "no").strip() or "no"
        filas.append(
            {
                "rol": "hijo",
                "index": i,
                "parentesco": "Hijo/a",
                "sexo": sexo_t,
                "sexo_label": _sexo_label(sexo_t),
                "nacimiento": nacimiento,
                "nacimiento_label": nacimiento.strftime("%d/%m/%Y") if nacimiento else "",
                "edad": _edad_anios(nacimiento, fecha_simulacion) if nacimiento else None,
                "invalidez": invalidez,
                "invalidez_label": _INVALIDEZ_LABEL.get(invalidez, ""),
                "relacion_label": _RELACION_LABEL.get(comun, "No común"),
            }
        )

    return filas


def _resumen_desde(simulador_form: SimuladorForm, fecha_simulacion: date) -> dict[str, Any]:
    return {
        "fecha_simulacion": fecha_simulacion.strftime("%d/%m/%Y"),
        "tipo_pension": dict(_TIPOS_PENSION).get(simulador_form.tipo_pension, "Vejez edad"),
        "saldo_uf": _fmt_uf(simulador_form.saldo_uf),
        "tasa_venta_pct": _fmt_uf(simulador_form.tasa_venta_pct),
        "meses_garantizados": simulador_form.meses_garantizados,
        "meses_aumento_temporal": simulador_form.meses_aumento_temporal,
        "porcentaje_aumento_temporal": _fmt_uf(simulador_form.porcentaje_aumento_temporal),
        "anios_diferidos": simulador_form.anios_diferidos,
    }


def _resultado_desde(resultado: Any, simulador_form: SimuladorForm) -> dict[str, Any]:
    return {
        "pension_mensual": _fmt_uf(resultado.pension_mensual),
        "saldo_total": _fmt_uf(simulador_form.saldo_uf),
        "tasa_venta": _fmt_uf(simulador_form.tasa_venta_pct),
        "renta_temporal": (
            _fmt_uf(resultado.renta_temporal_mensual)
            if resultado.renta_temporal_mensual is not None
            else None
        ),
        "meses_diferidos": resultado.meses_diferidos,
        "es_renta_temporal": simulador_form.anios_diferidos > 0,
    }


def _estudio_vacio() -> dict[str, Any]:
    """Contexto de un estudio de trabajo vacío (sin filas ni huella ni id)."""
    return {
        "estudio_json": "[]",
        "estudio_huella": "",
        "estudio_id": "",
        "estudio_filas": [],
        "estudio_aviso": None,
        "estudio_no_vacio": False,
        "estudio_no_guardado": False,
        "estudio_abierto_editable": False,
        "estudio_no_encontrado": False,
    }


def _form_context(
    request: Request,
    lead_id: str,
    lead: dict[str, Any] | None,
    *,
    form_values: Mapping[str, Any] | None = None,
    simulador_errores: list[str] | None = None,
    fecha_simulacion: date | None = None,
    resumen: dict[str, Any] | None = None,
    resultado: dict[str, Any] | None = None,
    escenario: Escenario | None = None,
    sin_lead: bool = False,
    estudio: dict[str, Any] | None = None,
    crear_lead_errores: list[str] | None = None,
    crear_lead_abierto: bool = False,
) -> dict[str, Any]:
    user = _require_web_user(request)
    fecha = fecha_simulacion or datetime.now(CRM_TZ).date()
    fv = dict(form_values) if form_values else {}
    context: dict[str, Any] = {
        "request": request,
        "selected_user": user,
        "active_nav": "simulador" if sin_lead else "leads",
        "page_title": "Estudio de pensión",
        "lead_id": lead_id,
        "selected_lead": lead,
        "sin_lead": sin_lead,
        "can_view_executive_dashboard": bool(user)
        and (user is not None and user.role in {"ceo", "cto"}),
        "web_env_label": getattr(request.app.state, "web_env_label", ""),
        "public_site_url": getattr(request.app.state, "web_public_site_url", None),
        "csrf_token": _get_csrf_token(request),
        "return_to_url": None if sin_lead else f"/leads/{lead_id}",
        "form_values": fv,
        "simulador_errores": simulador_errores or [],
        "fecha_simulacion": fecha,
        "fecha_simulacion_label": fecha.strftime("%d/%m/%Y"),
        "tipo_pension_options": _TIPOS_PENSION,
        "familia": _familia_desde(lead, form_values, fecha, sin_lead=sin_lead),
        "resumen": resumen,
        "resultado": resultado,
        "escenario_descripcion": escenario.descripcion if escenario else "",
        "crear_lead_errores": crear_lead_errores or [],
        "crear_lead_abierto": crear_lead_abierto,
    }
    context.update(estudio or _estudio_vacio())
    if lead is not None:
        context["sexo_precargado"] = _sexo_desde_genero(lead.get("genero"))
        context["fecha_nacimiento_precargada"] = _fecha_desde_valor(lead.get("fecha_nacimiento"))
    if sin_lead:
        context.update(_crear_lead_context(request, fv))
    return context


def _validation_error_messages(exc: ValidationError) -> list[str]:
    """Mensajes claros en español de un ``ValidationError`` de Pydantic (sin el prefijo técnico).

    Pydantic v2 antepone ``"Value error, "`` al mensaje de los ``ValueError`` levantados en los
    validadores; se recupera el texto original para mostrarlo al usuario.
    """
    messages: list[str] = []
    for error in exc.errors():
        ctx = error.get("ctx") or {}
        original = ctx.get("error")
        if isinstance(original, Exception):
            messages.append(str(original))
            continue
        msg = str(error.get("msg", ""))
        if msg.startswith("Value error, "):
            msg = msg[len("Value error, ") :]
        messages.append(msg)
    return messages or ["Los datos del formulario no son válidos. Revisa los campos ingresados."]


def _render_simulador(
    request: Request,
    lead_id: str,
    lead: dict[str, Any] | None,
    form: Mapping[str, Any],
    *,
    fecha_simulacion: date,
    errores: list[str] | None = None,
    resumen: dict[str, Any] | None = None,
    resultado: dict[str, Any] | None = None,
    escenario: Escenario | None = None,
    status_code: int = 200,
    sin_lead: bool = False,
    estudio: dict[str, Any] | None = None,
    crear_lead_errores: list[str] | None = None,
    crear_lead_abierto: bool = False,
):
    context = _form_context(
        request,
        lead_id,
        lead,
        form_values=dict(form),
        simulador_errores=errores,
        fecha_simulacion=fecha_simulacion,
        resumen=resumen,
        resultado=resultado,
        escenario=escenario,
        sin_lead=sin_lead,
        estudio=estudio,
        crear_lead_errores=crear_lead_errores,
        crear_lead_abierto=crear_lead_abierto,
    )
    return request.app.state.templates.TemplateResponse(
        request, "simulador.html", context, status_code=status_code
    )


@router.get("/leads/{lead_id}/simulador", response_class=HTMLResponse)
def simulador_form(request: Request, lead_id: str):
    user = _require_web_user(request)
    if user is None:
        return RedirectResponse(url="/login", status_code=307)
    if not SimuladorService.can_simulate(user):
        return PlainTextResponse(_NO_AUTORIZADO, status_code=403)

    service = _resolve_service(request)
    lead = service.get_solicitud_detalle_masked(lead_id, user=user)
    if lead is None:
        context = _form_context(request, lead_id, lead=None)
        context["lead_not_found"] = True
        return request.app.state.templates.TemplateResponse(
            request, "simulador.html", context, status_code=404
        )

    if request.query_params.get("estudio"):
        return _abrir_estudio(request, user, lead_id, lead, sin_lead=False)

    return _render_simulador(
        request, lead_id, lead, {}, fecha_simulacion=datetime.now(CRM_TZ).date()
    )


def _normalizar_intent(form: Mapping[str, Any]) -> str:
    """Determina el intent del POST; un valor desconocido se trata como ``simular``."""
    intent = str(form.get("intent") or "descargar_pdf").strip()
    if intent not in {"simular", "descargar_pdf", "agregar", "eliminar", "limpiar", "guardar"}:
        # Un formulario viejo (p. ej. con «continuar») o manipulado nunca genera PDF ni auditoría.
        return "simular"
    return intent


def _conyuge_e_hijos(
    simulador_form: SimuladorForm,
) -> tuple[Persona | None, tuple[Hijo, ...]]:
    """Construye el cónyuge y los hijos del formulario validado (para el motor y la auditoría)."""
    conyuge = (
        Persona(sexo=simulador_form.conyuge.sexo, nacimiento=simulador_form.conyuge.nacimiento)
        if simulador_form.conyuge is not None
        else None
    )
    hijos = tuple(
        Hijo(
            sexo=h.sexo,
            nacimiento=h.nacimiento,
            comun=h.comun,
            invalidez=h.invalidez,
        )
        for h in simulador_form.hijos
    )
    return conyuge, hijos


def _calcular_resultado(
    simulador_form: SimuladorForm,
    causante: Persona,
    conyuge: Persona | None,
    hijos: tuple[Hijo, ...],
    fecha_simulacion: date,
) -> Resultado:
    """Ejecuta el motor puro; las validaciones de negocio las convierte el llamador en 422."""
    return SimuladorService().simular(
        fecha_simulacion=fecha_simulacion,
        saldo_uf=simulador_form.saldo_uf,
        tasa_venta_pct=simulador_form.tasa_venta_pct,
        causante=causante,
        conyuge=conyuge,
        hijos=hijos,
        meses_garantizados=simulador_form.meses_garantizados,
        meses_aumento_temporal=simulador_form.meses_aumento_temporal,
        porcentaje_aumento_temporal=simulador_form.porcentaje_aumento_temporal,
        anios_diferidos=simulador_form.anios_diferidos,
        porcentaje_rvd=simulador_form.porcentaje_rvd,
    )


def _responder_pagina(
    request: Request,
    lead_id: str,
    lead: dict[str, Any] | None,
    form: Mapping[str, Any],
    *,
    fecha_simulacion: date,
    simulador_form: SimuladorForm,
    resultado: Resultado,
    escenario: Escenario,
    sin_lead: bool,
    estudio: dict[str, Any] | None = None,
):
    """«Simular»/«Agregar»: muestra el resultado en la misma pagina, sin persistir ni auditar."""
    return _render_simulador(
        request,
        lead_id,
        lead,
        form,
        fecha_simulacion=fecha_simulacion,
        resumen=_resumen_desde(simulador_form, fecha_simulacion),
        resultado=_resultado_desde(resultado, simulador_form),
        escenario=escenario,
        sin_lead=sin_lead,
        estudio=estudio,
    )


def _auditar_descarga(
    user: AuthenticatedUser,
    lead_id: str,
    *,
    sin_lead: bool,
    codigo: str,
    fecha_simulacion: date,
    simulador_form: SimuladorForm,
    resultado: Resultado,
    escenario: Escenario,
    causante: Persona,
    conyuge: Persona | None,
    hijos: tuple[Hijo, ...],
) -> Response | None:
    """Registra el evento append-only de auditoría (AC-11); devuelve 500 si falla."""
    try:
        SimuladorService().record_event(
            id_lead=None if sin_lead else lead_id,
            actor=user,
            tipo_escenario=escenario.tipo,
            codigo=codigo,
            fecha_simulacion=fecha_simulacion,
            saldo_uf=simulador_form.saldo_uf,
            tasa_venta_pct=simulador_form.tasa_venta_pct,
            valor_uf=simulador_form.valor_uf,
            meses_garantizados=simulador_form.meses_garantizados,
            meses_aumento_temporal=simulador_form.meses_aumento_temporal,
            porcentaje_aumento_temporal=simulador_form.porcentaje_aumento_temporal,
            anios_diferidos=simulador_form.anios_diferidos,
            porcentaje_rvd=simulador_form.porcentaje_rvd,
            causante=causante,
            conyuge=conyuge,
            hijos=hijos,
            resultado=resultado,
        )
    except Exception:
        return PlainTextResponse(
            "No fue posible generar el PDF. Intenta nuevamente.", status_code=500
        )
    return None


def _responder_pdf(
    user: AuthenticatedUser,
    lead_id: str,
    *,
    sin_lead: bool,
    nombre_cliente: str,
    fecha_simulacion: date,
    simulador_form: SimuladorForm,
    resultado: Resultado,
    escenario: Escenario,
    causante: Persona,
    conyuge: Persona | None,
    hijos: tuple[Hijo, ...],
):
    """«Descargar PDF»: genera el PDF en memoria y registra el evento append-only de auditoría."""
    codigo = codigo_verificacion(
        fecha_simulacion=fecha_simulacion,
        saldo_uf=simulador_form.saldo_uf,
        tasa_venta_pct=simulador_form.tasa_venta_pct,
        causante=causante,
        conyuge=conyuge,
        hijos=hijos,
        meses_garantizados=simulador_form.meses_garantizados,
        meses_aumento_temporal=simulador_form.meses_aumento_temporal,
        porcentaje_aumento_temporal=simulador_form.porcentaje_aumento_temporal,
        anios_diferidos=simulador_form.anios_diferidos,
        porcentaje_rvd=simulador_form.porcentaje_rvd,
    )

    now = datetime.now(CRM_TZ)
    try:
        pdf = generar_pdf(
            fecha_hora=now,
            ejecutivo=user.display_name,
            lead_nombre=nombre_cliente,
            sexo_causante=causante.sexo,
            causante_nacimiento=causante.nacimiento,
            tiene_conyuge=conyuge is not None,
            escenario=escenario,
            resultado=resultado,
            tasa_venta_pct=simulador_form.tasa_venta_pct,
            valor_uf=simulador_form.valor_uf,
            saldo_uf=simulador_form.saldo_uf,
            meses_garantizados=simulador_form.meses_garantizados,
            meses_aumento_temporal=simulador_form.meses_aumento_temporal,
            porcentaje_aumento_temporal=simulador_form.porcentaje_aumento_temporal,
            anios_diferidos=simulador_form.anios_diferidos,
            codigo=codigo,
        )
    except Exception:
        return PlainTextResponse(
            "No fue posible generar el PDF. Intenta nuevamente.", status_code=500
        )

    # AC-11: evento append-only tras un PDF exitoso (fail-closed); en sin lead ``id_lead`` es NULL.
    error = _auditar_descarga(
        user,
        lead_id,
        sin_lead=sin_lead,
        codigo=codigo,
        fecha_simulacion=fecha_simulacion,
        simulador_form=simulador_form,
        resultado=resultado,
        escenario=escenario,
        causante=causante,
        conyuge=conyuge,
        hijos=hijos,
    )
    if error is not None:
        return error

    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{_simulacion_filename(now)}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


def _render_error(
    request: Request,
    lead_id: str,
    lead: dict[str, Any] | None,
    form: Mapping[str, Any],
    *,
    fecha_simulacion: date,
    errores: list[str],
    sin_lead: bool,
    estudio: dict[str, Any] | None = None,
):
    """Renderiza el formulario con errores de validación en 422, conservando lo ingresado."""
    return _render_simulador(
        request,
        lead_id,
        lead,
        form,
        fecha_simulacion=fecha_simulacion,
        errores=errores,
        status_code=422,
        sin_lead=sin_lead,
        estudio=estudio,
    )


def _clasificar_escenario_form(
    simulador_form: SimuladorForm, conyuge: Persona | None, hijos: tuple[Hijo, ...]
) -> Escenario:
    """Clasifica el escenario del formulario validado (para el PDF y la auditoría)."""
    return clasificar_escenario(
        anios_diferidos=simulador_form.anios_diferidos,
        tiene_conyuge=conyuge is not None,
        n_hijos=len(hijos),
        con_garantia_aumento=bool(
            simulador_form.meses_garantizados or simulador_form.meses_aumento_temporal
        ),
    )


@dataclass
class _AccionCtx:
    request: Request
    user: AuthenticatedUser
    lead_id: str
    lead: dict[str, Any] | None
    form: Mapping[str, Any]
    fecha_simulacion: date
    simulador_form: SimuladorForm
    causante: Persona
    conyuge: Persona | None
    hijos: tuple[Hijo, ...]
    condiciones: list[CondicionesEstudio]
    huella_actual: str
    nombre_cliente: str
    sin_lead: bool


def _ctx_estudio_error(ctx: _AccionCtx, errores: list[str]):
    # Muestra las filas del estudio (no una tabla vacía) y el estado editable correcto en un
    # 422. Si las filas no se pueden recalcular (p. ej. datos fijos cambiados), se muestran
    # igual con sus condiciones y la pensión en «—» (AC-15, hallazgo F6).
    try:
        filas = _recalcular_estudio(
            ctx.condiciones,
            ctx.fecha_simulacion,
            ctx.simulador_form,
            ctx.causante,
            ctx.conyuge,
            ctx.hijos,
        )
        estudio_filas = _estudio_display(filas)
    except SimulacionInvalidaError:
        estudio_filas = _estudio_display_condiciones(ctx.condiciones)
    estudio = {
        "estudio_json": _condiciones_json(ctx.condiciones),
        "estudio_huella": ctx.huella_actual,
        "estudio_id": _estudio_id_desde(ctx.form) or "",
        "estudio_filas": estudio_filas,
        "estudio_aviso": None,
        "estudio_no_vacio": bool(ctx.condiciones),
        "estudio_no_guardado": bool(ctx.condiciones),
        "estudio_abierto_editable": _abierto_editable(ctx),
    }
    return _render_error(
        ctx.request,
        ctx.lead_id,
        ctx.lead,
        ctx.form,
        fecha_simulacion=ctx.fecha_simulacion,
        errores=errores,
        sin_lead=ctx.sin_lead,
        estudio=estudio,
    )


def _validar_huella_estudio(ctx: _AccionCtx):
    """Valida la huella de datos fijos cuando hay estudio en curso (AC-3)."""
    if not ctx.condiciones:
        return None
    huella_enviada = str(ctx.form.get("estudio_huella") or "").strip()
    if not _huella_valida(huella_enviada):
        return _ctx_estudio_error(ctx, [_ESTUDIO_INVALIDO])
    if huella_enviada != ctx.huella_actual:
        return _ctx_estudio_error(ctx, [_ESTUDIO_DATOS_FIJOS])
    return None


def _simulador_y_descargar(ctx: _AccionCtx, intent: str):
    """Resuelve «simular» (página) y «descargar_pdf» (individual o estudio)."""
    # Descargar un estudio con filas recalcula por fila (no usa la tasa del formulario):
    # se resuelve antes de calcular el resultado individual.
    if intent == "descargar_pdf" and ctx.condiciones:
        return _responder_pdf_estudio(
            ctx.user,
            ctx.lead_id,
            sin_lead=ctx.sin_lead,
            nombre_cliente=ctx.nombre_cliente,
            fecha_simulacion=ctx.fecha_simulacion,
            simulador_form=ctx.simulador_form,
            causante=ctx.causante,
            conyuge=ctx.conyuge,
            hijos=ctx.hijos,
            condiciones=ctx.condiciones,
        )

    escenario = _clasificar_escenario_form(ctx.simulador_form, ctx.conyuge, ctx.hijos)
    try:
        resultado = _calcular_resultado(
            ctx.simulador_form, ctx.causante, ctx.conyuge, ctx.hijos, ctx.fecha_simulacion
        )
    except SimulacionInvalidaError as exc:
        return _render_error(
            ctx.request,
            ctx.lead_id,
            ctx.lead,
            ctx.form,
            fecha_simulacion=ctx.fecha_simulacion,
            errores=[str(exc)],
            sin_lead=ctx.sin_lead,
        )

    if intent == "simular":
        filas = _recalcular_estudio(
            ctx.condiciones,
            ctx.fecha_simulacion,
            ctx.simulador_form,
            ctx.causante,
            ctx.conyuge,
            ctx.hijos,
        )
        estudio = _estudio_context(
            ctx.condiciones,
            filas,
            ctx.huella_actual,
            _estudio_id_desde(ctx.form),
            abierto_editable=_abierto_editable(ctx),
        )
        return _responder_pagina(
            ctx.request,
            ctx.lead_id,
            ctx.lead,
            ctx.form,
            fecha_simulacion=ctx.fecha_simulacion,
            simulador_form=ctx.simulador_form,
            resultado=resultado,
            escenario=escenario,
            sin_lead=ctx.sin_lead,
            estudio=estudio,
        )

    # «descargar_pdf» individual (estudio vacío): usa el resultado recién calculado.
    return _responder_pdf(
        ctx.user,
        ctx.lead_id,
        sin_lead=ctx.sin_lead,
        nombre_cliente=ctx.nombre_cliente,
        fecha_simulacion=ctx.fecha_simulacion,
        simulador_form=ctx.simulador_form,
        resultado=resultado,
        escenario=escenario,
        causante=ctx.causante,
        conyuge=ctx.conyuge,
        hijos=ctx.hijos,
    )


def _tasa_es_requerida(intent: str, condiciones: list[CondicionesEstudio]) -> bool:
    """La tasa de venta no es un dato fijo (cada fila guarda la suya): solo se exige para
    «simular», «agregar» y la descarga de una simulación individual (sin estudio)."""
    return intent in {"simular", "agregar"} or (intent == "descargar_pdf" and not condiciones)


def _simulador_accion(
    request: Request,
    user: AuthenticatedUser,
    *,
    lead_id: str,
    lead: dict[str, Any] | None,
    causante: Persona,
    nombre_cliente: str,
    sin_lead: bool,
    form: Mapping[str, Any],
):
    """Despacha un POST del simulador/estudio (con lead y sin lead): valida y responde."""
    intent = _normalizar_intent(form)
    fecha_simulacion = datetime.now(CRM_TZ).date()

    try:
        condiciones = parse_estudio(form.get("estudio"))
    except EstudioInvalidoError:
        return _estudio_error_render(
            request, lead_id, lead, form, fecha_simulacion, [_ESTUDIO_INVALIDO], sin_lead
        )

    try:
        simulador_form = _parse_simulador_form(
            form, tasa_opcional=not _tasa_es_requerida(intent, condiciones)
        )
    except ValidationError as exc:
        return _render_error(
            request,
            lead_id,
            lead,
            form,
            fecha_simulacion=fecha_simulacion,
            errores=_validation_error_messages(exc),
            sin_lead=sin_lead,
        )

    conyuge, hijos = _conyuge_e_hijos(simulador_form)

    datos_fijos = datos_fijos_desde(
        saldo_uf=simulador_form.saldo_uf,
        valor_uf=simulador_form.valor_uf,
        causante=causante,
        conyuge=conyuge,
        hijos=hijos,
    )
    ctx = _AccionCtx(
        request,
        user,
        lead_id,
        lead,
        form,
        fecha_simulacion,
        simulador_form,
        causante,
        conyuge,
        hijos,
        condiciones,
        huella_datos_fijos(datos_fijos),
        nombre_cliente,
        sin_lead,
    )

    # «Limpiar estudio» vacía el estudio sin exigir la huella de datos fijos (AC-15 e): permite
    # recuperarse cuando el usuario cambió saldo/valor UF/grupo familiar con un estudio en curso.
    if intent == "limpiar":
        return _estudio_limpiar(ctx)

    error = _validar_huella_estudio(ctx)
    if error is not None:
        return error

    if intent == "agregar":
        return _estudio_agregar(ctx)
    if intent == "eliminar":
        return _estudio_eliminar(ctx)
    if intent == "guardar":
        return _estudio_guardar(ctx, datos_fijos)

    return _simulador_y_descargar(ctx, intent)


def _recalcular_estudio(
    condiciones: list[CondicionesEstudio],
    fecha_simulacion: date,
    simulador_form: SimuladorForm,
    causante: Persona,
    conyuge: Persona | None,
    hijos: tuple[Hijo, ...],
) -> list[FilaEstudioPDF]:
    """Recalcula las filas del estudio (solo cuando hay filas)."""
    if not condiciones:
        return []
    return recalcular_estudio(
        condiciones,
        fecha_simulacion=fecha_simulacion,
        saldo_uf=simulador_form.saldo_uf,
        valor_uf=simulador_form.valor_uf,
        causante=causante,
        conyuge=conyuge,
        hijos=hijos,
    )


def _condiciones_a_dicts(condiciones: list[CondicionesEstudio]) -> list[dict[str, Any]]:
    return [
        {
            "tasa": c.tasa_venta_pct,
            "meses_garantizados": c.meses_garantizados,
            "meses_aumento_temporal": c.meses_aumento_temporal,
            "porcentaje_aumento_temporal": c.porcentaje_aumento_temporal,
        }
        for c in condiciones
    ]


def _condiciones_json(condiciones: list[CondicionesEstudio]) -> str:
    return json.dumps(_condiciones_a_dicts(condiciones))


def _huella_valida(huella: str) -> bool:
    return len(huella) == 64 and all(c in "0123456789abcdef" for c in huella)


def _estudio_id_desde(form: Mapping[str, Any]) -> str | None:
    valor = str(form.get("estudio_id") or "").strip()
    return valor or None


def _abierto_editable(ctx: _AccionCtx) -> bool:
    """True si el estudio abierto en el formulario lo puede actualizar el usuario (AC-8)."""
    estudio_id = _estudio_id_desde(ctx.form)
    if not estudio_id:
        return False
    try:
        estudio = resolve_estudio_pension_service(ctx.request).obtener(estudio_id)
    except Exception:
        return False
    return EstudioPensionService.puede_actualizar(estudio, ctx.user)


def _estudio_display(filas: list[FilaEstudioPDF]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for i, f in enumerate(filas, 1):
        opcion = clasificar_fila_estudio(f)
        rows.append(
            {
                "numero": i,
                "opcion": "I" if opcion == "opcion_i" else "II",
                "opcion_label": "Opción I" if opcion == "opcion_i" else "Opción II",
                "tasa": _fmt_uf(f.tasa_venta_pct),
                "garantia": _anios(f.meses_garantizados) if f.meses_garantizados else "—",
                "aumento_anios": (
                    _anios(f.meses_aumento_temporal) if f.meses_aumento_temporal else "—"
                ),
                "aumento_pct": (
                    _fmt_uf(f.porcentaje_aumento_temporal) if f.meses_aumento_temporal else "—"
                ),
                "pension_uf": _fmt_uf(f.pension),
            }
        )
    return rows


def _estudio_display_condiciones(
    condiciones: list[CondicionesEstudio],
) -> list[dict[str, Any]]:
    """Muestra las filas del estudio solo con sus condiciones (sin pensión recalculada).

    Se usa como respaldo cuando un 422 no permite recalcular (datos fijos cambiados): la tabla
    sigue mostrando las filas del estudio con la pensión en «—» en vez de quedar vacía.
    """
    rows: list[dict[str, Any]] = []
    for i, c in enumerate(condiciones, 1):
        opcion = clasificar_fila_estudio(c)
        rows.append(
            {
                "numero": i,
                "opcion": "I" if opcion == "opcion_i" else "II",
                "opcion_label": "Opción I" if opcion == "opcion_i" else "Opción II",
                "tasa": _fmt_uf(c.tasa_venta_pct),
                "garantia": _anios(c.meses_garantizados) if c.meses_garantizados else "—",
                "aumento_anios": (
                    _anios(c.meses_aumento_temporal) if c.meses_aumento_temporal else "—"
                ),
                "aumento_pct": (
                    _fmt_uf(c.porcentaje_aumento_temporal) if c.meses_aumento_temporal else "—"
                ),
                "pension_uf": "—",
            }
        )
    return rows


def _estudio_context(
    condiciones: list[CondicionesEstudio],
    filas: list[FilaEstudioPDF],
    huella: str,
    estudio_id: str | None,
    *,
    aviso: str | None = None,
    abierto_editable: bool = False,
    no_guardado: bool | None = None,
) -> dict[str, Any]:
    if no_guardado is None:
        no_guardado = bool(condiciones) and not estudio_id
    return {
        "estudio_json": _condiciones_json(condiciones),
        "estudio_huella": huella,
        "estudio_id": estudio_id or "",
        "estudio_filas": _estudio_display(filas),
        "estudio_aviso": aviso,
        "estudio_no_vacio": bool(condiciones),
        "estudio_no_guardado": no_guardado,
        "estudio_abierto_editable": abierto_editable,
    }


def _estudio_error_render(
    request: Request,
    lead_id: str,
    lead: dict[str, Any] | None,
    form: Mapping[str, Any],
    fecha_simulacion: date,
    errores: list[str],
    sin_lead: bool,
):
    raw = str(form.get("estudio") or "").strip()
    estudio: dict[str, Any] = {
        "estudio_json": raw or "[]",
        "estudio_huella": str(form.get("estudio_huella") or "").strip(),
        "estudio_id": str(form.get("estudio_id") or "").strip(),
        "estudio_filas": [],
        "estudio_aviso": None,
        "estudio_no_vacio": raw not in ("", "[]"),
        "estudio_no_guardado": raw not in ("", "[]")
        and not str(form.get("estudio_id") or "").strip(),
        "estudio_abierto_editable": False,
    }
    return _render_error(
        request,
        lead_id,
        lead,
        form,
        fecha_simulacion=fecha_simulacion,
        errores=errores,
        sin_lead=sin_lead,
        estudio=estudio,
    )


def _estudio_agregar(ctx: _AccionCtx):
    if ctx.simulador_form.anios_diferidos > 0:
        return _ctx_estudio_error(ctx, [_ESTUDIO_RVD])
    if len(ctx.condiciones) >= 10:
        return _ctx_estudio_error(ctx, [_ESTUDIO_LIMITE])

    escenario = _clasificar_escenario_form(ctx.simulador_form, ctx.conyuge, ctx.hijos)
    try:
        resultado = _calcular_resultado(
            ctx.simulador_form, ctx.causante, ctx.conyuge, ctx.hijos, ctx.fecha_simulacion
        )
    except SimulacionInvalidaError as exc:
        return _ctx_estudio_error(ctx, [str(exc)])

    nueva = CondicionesEstudio(
        tasa_venta_pct=ctx.simulador_form.tasa_venta_pct,
        meses_garantizados=ctx.simulador_form.meses_garantizados,
        meses_aumento_temporal=ctx.simulador_form.meses_aumento_temporal,
        porcentaje_aumento_temporal=ctx.simulador_form.porcentaje_aumento_temporal,
    )
    if nueva in ctx.condiciones:
        return _ctx_estudio_error(ctx, [_ESTUDIO_DUPLICADA])

    nuevas = [*ctx.condiciones, nueva]
    filas = _recalcular_estudio(
        nuevas, ctx.fecha_simulacion, ctx.simulador_form, ctx.causante, ctx.conyuge, ctx.hijos
    )
    estudio = _estudio_context(
        nuevas,
        filas,
        ctx.huella_actual,
        _estudio_id_desde(ctx.form),
        abierto_editable=_abierto_editable(ctx),
        no_guardado=True,
    )
    return _responder_pagina(
        ctx.request,
        ctx.lead_id,
        ctx.lead,
        ctx.form,
        fecha_simulacion=ctx.fecha_simulacion,
        simulador_form=ctx.simulador_form,
        resultado=resultado,
        escenario=escenario,
        sin_lead=ctx.sin_lead,
        estudio=estudio,
    )


def _estudio_eliminar(ctx: _AccionCtx):
    try:
        n = int(str(ctx.form.get("fila") or "").strip())
    except ValueError:
        return _ctx_estudio_error(ctx, [_ESTUDIO_FILA_INEXISTENTE])
    if n < 1 or n > len(ctx.condiciones):
        return _ctx_estudio_error(ctx, [_ESTUDIO_FILA_INEXISTENTE])
    nuevas = [c for i, c in enumerate(ctx.condiciones, 1) if i != n]
    filas = _recalcular_estudio(
        nuevas, ctx.fecha_simulacion, ctx.simulador_form, ctx.causante, ctx.conyuge, ctx.hijos
    )
    estudio = _estudio_context(
        nuevas,
        filas,
        ctx.huella_actual,
        _estudio_id_desde(ctx.form),
        abierto_editable=_abierto_editable(ctx),
        no_guardado=True,
    )
    return _render_simulador(
        ctx.request,
        ctx.lead_id,
        ctx.lead,
        ctx.form,
        fecha_simulacion=ctx.fecha_simulacion,
        sin_lead=ctx.sin_lead,
        estudio=estudio,
    )


def _estudio_limpiar(ctx: _AccionCtx):
    return _render_simulador(
        ctx.request,
        ctx.lead_id,
        ctx.lead,
        ctx.form,
        fecha_simulacion=ctx.fecha_simulacion,
        sin_lead=ctx.sin_lead,
        estudio=_estudio_vacio(),
    )


def _estudio_guardar(ctx: _AccionCtx, datos_fijos: dict[str, Any]):
    if not ctx.condiciones:
        return _ctx_estudio_error(ctx, [_ESTUDIO_VACIO_GUARDAR])
    try:
        filas = _recalcular_estudio(
            ctx.condiciones,
            ctx.fecha_simulacion,
            ctx.simulador_form,
            ctx.causante,
            ctx.conyuge,
            ctx.hijos,
        )
    except SimulacionInvalidaError:
        return _ctx_estudio_error(ctx, [_ESTUDIO_INVALIDO])

    servicio = resolve_estudio_pension_service(ctx.request)
    try:
        row, aviso = servicio.guardar(
            id_lead=None if ctx.sin_lead else ctx.lead_id,
            nombre_cliente=ctx.nombre_cliente if ctx.sin_lead else None,
            datos_fijos=datos_fijos,
            simulaciones=_condiciones_a_dicts(ctx.condiciones),
            actor=ctx.user,
            estudio_id=_estudio_id_desde(ctx.form),
        )
    except EstudioPensionError as exc:
        return _ctx_estudio_error(ctx, [str(exc)])
    except Exception:
        return _ctx_estudio_error(ctx, ["No fue posible guardar el estudio. Intenta nuevamente."])

    estudio = _estudio_context(
        ctx.condiciones,
        filas,
        ctx.huella_actual,
        str(row["id_estudio"]),
        aviso=aviso or _ESTUDIO_GUARDADO_OK,
        abierto_editable=True,
        no_guardado=False,
    )
    return _render_simulador(
        ctx.request,
        ctx.lead_id,
        ctx.lead,
        ctx.form,
        fecha_simulacion=ctx.fecha_simulacion,
        sin_lead=ctx.sin_lead,
        estudio=estudio,
    )


def _responder_pdf_estudio(
    user: AuthenticatedUser,
    lead_id: str,
    *,
    sin_lead: bool,
    nombre_cliente: str,
    fecha_simulacion: date,
    simulador_form: SimuladorForm,
    causante: Persona,
    conyuge: Persona | None,
    hijos: tuple[Hijo, ...],
    condiciones: list[CondicionesEstudio],
):
    """«Descargar estudio de pensión (PDF)»: N filas, N eventos de auditoría (AC-6, AC-7)."""
    filas = recalcular_estudio(
        condiciones,
        fecha_simulacion=fecha_simulacion,
        saldo_uf=simulador_form.saldo_uf,
        valor_uf=simulador_form.valor_uf,
        causante=causante,
        conyuge=conyuge,
        hijos=hijos,
    )
    now = datetime.now(CRM_TZ)
    try:
        pdf = generar_pdf_estudio(
            fecha_hora=now,
            ejecutivo=user.display_name,
            lead_nombre=nombre_cliente,
            sexo_causante=causante.sexo,
            causante_nacimiento=causante.nacimiento,
            tiene_conyuge=conyuge is not None,
            saldo_uf=simulador_form.saldo_uf,
            valor_uf=simulador_form.valor_uf,
            filas=filas,
        )
    except Exception:
        return PlainTextResponse(
            "No fue posible generar el PDF. Intenta nuevamente.", status_code=500
        )

    try:
        SimuladorService().record_estudio_events(
            id_lead=None if sin_lead else lead_id,
            actor=user,
            fecha_simulacion=fecha_simulacion,
            saldo_uf=simulador_form.saldo_uf,
            valor_uf=simulador_form.valor_uf,
            causante=causante,
            conyuge=conyuge,
            hijos=hijos,
            filas=filas,
        )
    except Exception:
        return PlainTextResponse(
            "No fue posible generar el PDF. Intenta nuevamente.", status_code=500
        )

    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{_simulacion_filename(now)}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


def _persona_desde_dict(d: Any) -> Persona | None:
    if not d:
        return None
    return Persona(sexo=d["sexo"], nacimiento=date.fromisoformat(d["nacimiento"]))


def _estudio_fecha_label_sim(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        try:
            return value.astimezone(CRM_TZ).strftime("%d/%m/%Y %H:%M")
        except (ValueError, OSError):
            return value.strftime("%d/%m/%Y %H:%M")
    return str(value)


def _datos_fijos_a_personas(
    datos_fijos: dict[str, Any],
) -> tuple[Persona | None, Persona | None, tuple[Hijo, ...]]:
    causante = _persona_desde_dict(datos_fijos.get("causante"))
    conyuge = _persona_desde_dict(datos_fijos.get("conyuge"))
    hijos = tuple(
        Hijo(
            sexo=h["sexo"],
            nacimiento=date.fromisoformat(h["nacimiento"]),
            comun=bool(h.get("comun")),
            invalidez=h.get("invalidez", "no"),
        )
        for h in (datos_fijos.get("hijos") or [])
    )
    return causante, conyuge, hijos


def _condiciones_desde_simulaciones(simulaciones: list[dict[str, Any]]) -> list[CondicionesEstudio]:
    return [
        CondicionesEstudio(
            tasa_venta_pct=float(s["tasa"]),
            meses_garantizados=int(s["meses_garantizados"]),
            meses_aumento_temporal=int(s["meses_aumento_temporal"]),
            porcentaje_aumento_temporal=float(s["porcentaje_aumento_temporal"]),
        )
        for s in simulaciones
    ]


def _form_values_desde_datos_fijos(
    datos_fijos: dict[str, Any], *, sin_lead: bool, nombre_cliente: str | None = None
) -> dict[str, Any]:
    fv: dict[str, Any] = {
        "saldo_uf": "" if datos_fijos.get("saldo_uf") is None else str(datos_fijos.get("saldo_uf")),
        "valor_uf": "" if datos_fijos.get("valor_uf") is None else str(datos_fijos.get("valor_uf")),
    }
    conyuge = datos_fijos.get("conyuge")
    if conyuge:
        fv["conyuge_sexo"] = conyuge["sexo"]
        fv["conyuge_nacimiento"] = conyuge["nacimiento"]
        fv["conyuge_invalidez"] = "no"
    for i, h in enumerate(datos_fijos.get("hijos") or [], 1):
        fv[f"hijo_sexo_{i}"] = h["sexo"]
        fv[f"hijo_nacimiento_{i}"] = h["nacimiento"]
        fv[f"hijo_comun_{i}"] = "1" if h.get("comun") else ""
        fv[f"hijo_invalidez_{i}"] = h.get("invalidez", "no")
    if sin_lead:
        causante = datos_fijos.get("causante") or {}
        fv["nombre_cliente"] = nombre_cliente or ""
        fv["causante_sexo"] = causante.get("sexo", "")
        fv["causante_nacimiento"] = causante.get("nacimiento", "")
    return fv


def _estudio_404(request: Request, lead_id: str, lead: dict[str, Any] | None, sin_lead: bool):
    context = _form_context(request, lead_id, lead, sin_lead=sin_lead)
    context["estudio_no_encontrado"] = True
    return request.app.state.templates.TemplateResponse(
        request, "simulador.html", context, status_code=404
    )


def _abrir_estudio(
    request: Request,
    user: AuthenticatedUser,
    lead_id: str,
    lead: dict[str, Any] | None,
    *,
    sin_lead: bool,
):
    raw_id = str(request.query_params.get("estudio") or "").strip()
    try:
        estudio_id = UUID(raw_id)
    except ValueError:
        return _estudio_404(request, lead_id, lead, sin_lead)

    servicio = resolve_estudio_pension_service(request)
    estudio = servicio.obtener(estudio_id)
    if estudio is None:
        return _estudio_404(request, lead_id, lead, sin_lead)
    if sin_lead:
        if estudio.get("id_lead") is not None:
            return _estudio_404(request, lead_id, lead, sin_lead)
        if not is_superuser(user.role) and estudio.get("creado_por_subject") != user.subject:
            return _estudio_404(request, lead_id, lead, sin_lead)
    elif str(estudio.get("id_lead") or "") != str(lead_id):
        return _estudio_404(request, lead_id, lead, sin_lead)

    datos_fijos = estudio.get("datos_fijos") or {}
    condiciones = _condiciones_desde_simulaciones(estudio.get("simulaciones") or [])
    causante, conyuge, hijos = _datos_fijos_a_personas(datos_fijos)
    if causante is None:
        return _estudio_404(request, lead_id, lead, sin_lead)

    fecha_simulacion = datetime.now(CRM_TZ).date()
    try:
        filas = recalcular_estudio(
            condiciones,
            fecha_simulacion=fecha_simulacion,
            saldo_uf=cast(float, datos_fijos.get("saldo_uf")),
            valor_uf=cast(float | None, datos_fijos.get("valor_uf")),
            causante=causante,
            conyuge=conyuge,
            hijos=hijos,
        )
    except SimulacionInvalidaError:
        return _estudio_error_render(
            request, lead_id, lead, {}, fecha_simulacion, [_ESTUDIO_INVALIDO_GUARDADO], sin_lead
        )

    huella = huella_datos_fijos(datos_fijos)
    abierto_editable = EstudioPensionService.puede_actualizar(estudio, user)
    aviso = _estudio_abierto_aviso(estudio)
    estudio_ctx = _estudio_context(
        condiciones,
        filas,
        huella,
        str(estudio["id_estudio"]),
        aviso=aviso,
        abierto_editable=abierto_editable,
        no_guardado=False,
    )
    form_values = _form_values_desde_datos_fijos(
        datos_fijos, sin_lead=sin_lead, nombre_cliente=estudio.get("nombre_cliente")
    )
    return _render_simulador(
        request,
        lead_id,
        lead,
        form_values,
        fecha_simulacion=fecha_simulacion,
        sin_lead=sin_lead,
        estudio=estudio_ctx,
    )


def _estudio_abierto_aviso(estudio: dict[str, Any]) -> str | None:
    updated = estudio.get("updated_at")
    if updated is None:
        return None
    try:
        fecha = updated.astimezone(CRM_TZ).strftime("%d/%m/%Y")
    except (ValueError, AttributeError):
        return None
    autor = estudio.get("creado_por_nombre") or estudio.get("creado_por_subject") or ""
    return (
        f"Estudio guardado el {fecha} por {autor}. "
        "Las pensiones se recalcularon con la fecha de hoy; el valor UF es el guardado."
    )


@router.get("/simulador/estudios", response_class=HTMLResponse)
def estudios_sin_lead_lista(request: Request):
    user = _require_web_user(request)
    if user is None:
        return RedirectResponse(url="/login", status_code=307)
    if not SimuladorService.can_simulate_sin_lead(user):
        return PlainTextResponse(_NO_AUTORIZADO, status_code=403)

    servicio = resolve_estudio_pension_service(request)
    es_socio = is_superuser(user.role)
    estudios = servicio.listar_sin_lead(
        autor_subject=None if es_socio else user.subject, incluir_todos=es_socio
    )
    for estudio in estudios:
        estudio["fecha_guardado_label"] = _estudio_fecha_label_sim(estudio.get("updated_at"))
        estudio["puede_eliminar"] = True
    context = {
        "request": request,
        "selected_user": user,
        "active_nav": "simulador",
        "page_title": "Estudios guardados",
        "sin_lead": True,
        "es_socio": es_socio,
        "estudios": estudios,
        "csrf_token": _get_csrf_token(request),
        "flash_message": _pop_flash(request),
        "can_view_executive_dashboard": _can_view_executive_dashboard(user),
        "web_env_label": getattr(request.app.state, "web_env_label", ""),
        "public_site_url": getattr(request.app.state, "web_public_site_url", None),
    }
    return request.app.state.templates.TemplateResponse(request, "estudios_guardados.html", context)


@router.post("/simulador/estudios/{id_estudio}/eliminar")
async def estudio_sin_lead_eliminar(request: Request, id_estudio: str):
    return await _eliminar_estudio_guardado(request, id_estudio, lead_id="", sin_lead=True)


@router.post("/leads/{lead_id}/simulador/estudios/{id_estudio}/eliminar")
async def estudio_lead_eliminar(request: Request, lead_id: str, id_estudio: str):
    return await _eliminar_estudio_guardado(request, id_estudio, lead_id=lead_id, sin_lead=False)


def _lead_en_alcance(request: Request, lead_id: str, user: AuthenticatedUser) -> bool:
    """True si el lead de la ruta está en el alcance del usuario (AC-11)."""
    return _resolve_service(request).get_solicitud_detalle_masked(lead_id, user=user) is not None


def _estudio_visible(
    estudio: dict[str, Any] | None,
    user: AuthenticatedUser,
    *,
    lead_id: str,
    sin_lead: bool,
) -> bool:
    """True si el estudio es visible para el usuario en esta ruta (AC-9, AC-10)."""
    if estudio is None:
        return False
    if sin_lead:
        if estudio.get("id_lead") is not None:
            return False
        return is_superuser(user.role) or estudio.get("creado_por_subject") == user.subject
    return str(estudio.get("id_lead") or "") == str(lead_id)


async def _eliminar_estudio_guardado(
    request: Request, id_estudio: str, *, lead_id: str, sin_lead: bool
):
    user = _require_web_user(request)
    if user is None:
        return RedirectResponse(url="/login", status_code=307)

    if sin_lead:
        if not SimuladorService.can_simulate_sin_lead(user):
            return PlainTextResponse(_NO_AUTORIZADO, status_code=403)
    else:
        if not SimuladorService.can_simulate(user):
            return PlainTextResponse(_NO_AUTORIZADO, status_code=403)
        # Mismo alcance del lead que abrir/listar/guardar (AC-11): cartera del Runner o del
        # Coordinador, todas para los Socios. Un lead fuera del alcance no revela su estudio.
        if not await run_in_threadpool(_lead_en_alcance, request, lead_id, user):
            return PlainTextResponse(_ESTUDIO_NO_ENCONTRADO, status_code=404)

    form = await request.form()
    if not _validate_csrf_token(request, str(form.get("csrf_token") or "")):
        return PlainTextResponse(
            "La sesion de seguridad ha expirado. Recarga la pagina e intenta nuevamente.",
            status_code=403,
        )

    try:
        estudio_id = UUID(str(id_estudio).strip())
    except ValueError:
        return PlainTextResponse(_ESTUDIO_NO_ENCONTRADO, status_code=404)

    servicio = resolve_estudio_pension_service(request)
    estudio = await run_in_threadpool(servicio.obtener, estudio_id)

    # Visibilidad primero (404), permiso después (403) (AC-9, AC-10): un estudio que no
    # pertenece a la ruta o no es visible nunca revela su existencia con un 403.
    if not _estudio_visible(estudio, user, lead_id=lead_id, sin_lead=sin_lead):
        return PlainTextResponse(_ESTUDIO_NO_ENCONTRADO, status_code=404)

    if not EstudioPensionService.puede_actualizar(estudio, user):
        return PlainTextResponse(_NO_AUTORIZADO, status_code=403)

    try:
        await run_in_threadpool(servicio.eliminar, estudio_id)
    except Exception:
        return PlainTextResponse(
            "No fue posible eliminar el estudio. Intenta nuevamente.", status_code=500
        )

    _set_flash(request, _ESTUDIO_ELIMINADO_OK)
    if sin_lead:
        return RedirectResponse(url="/simulador/estudios", status_code=303)
    return RedirectResponse(url=f"/leads/{lead_id}", status_code=303)


@router.post("/leads/{lead_id}/simulador")
async def simulador_accion(request: Request, lead_id: str):
    user = _require_web_user(request)
    if user is None:
        return RedirectResponse(url="/login", status_code=307)
    if not SimuladorService.can_simulate(user):
        return PlainTextResponse(_NO_AUTORIZADO, status_code=403)

    service = _resolve_service(request)
    lead = await run_in_threadpool(service.get_solicitud_detalle_masked, lead_id, user=user)
    if lead is None:
        return PlainTextResponse("No encontramos el lead solicitado.", status_code=404)

    form = await request.form()
    if not _validate_csrf_token(request, str(form.get("csrf_token") or "")):
        return PlainTextResponse(
            "La sesion de seguridad ha expirado. Recarga la pagina e intenta nuevamente.",
            status_code=403,
        )

    try:
        causante = _causante_desde_lead(lead)
    except SimulacionInvalidaError as exc:
        return _render_simulador(
            request,
            lead_id,
            lead,
            form,
            fecha_simulacion=datetime.now(CRM_TZ).date(),
            errores=[str(exc)],
            status_code=422,
        )

    return await run_in_threadpool(
        _simulador_accion,
        request,
        user,
        lead_id=lead_id,
        lead=lead,
        causante=causante,
        nombre_cliente=str(lead.get("nombre_completo") or ""),
        sin_lead=False,
        form=form,
    )


@router.get("/simulador", response_class=HTMLResponse)
def simulador_sin_lead_form(request: Request):
    user = _require_web_user(request)
    if user is None:
        return RedirectResponse(url="/login", status_code=307)
    if not SimuladorService.can_simulate_sin_lead(user):
        return PlainTextResponse(_NO_AUTORIZADO, status_code=403)

    if request.query_params.get("estudio"):
        return _abrir_estudio(request, user, "", None, sin_lead=True)

    return _render_simulador(
        request,
        "",
        None,
        {},
        fecha_simulacion=datetime.now(CRM_TZ).date(),
        sin_lead=True,
    )


@router.post("/simulador")
async def simulador_sin_lead_accion(request: Request):
    user = _require_web_user(request)
    if user is None:
        return RedirectResponse(url="/login", status_code=307)
    if not SimuladorService.can_simulate_sin_lead(user):
        return PlainTextResponse(_NO_AUTORIZADO, status_code=403)

    form = await request.form()
    if not _validate_csrf_token(request, str(form.get("csrf_token") or "")):
        return PlainTextResponse(
            "La sesion de seguridad ha expirado. Recarga la pagina e intenta nuevamente.",
            status_code=403,
        )

    try:
        cliente = _parse_sin_lead_cliente_form(form)
    except ValidationError as exc:
        return _render_simulador(
            request,
            "",
            None,
            form,
            fecha_simulacion=datetime.now(CRM_TZ).date(),
            errores=_validation_error_messages(exc),
            status_code=422,
            sin_lead=True,
        )

    return await run_in_threadpool(
        _simulador_accion,
        request,
        user,
        lead_id="",
        lead=None,
        causante=_causante_desde_cliente(cliente),
        nombre_cliente=cliente.nombre_cliente or "",
        sin_lead=True,
        form=form,
    )


# --------------------------------------------------------------------------- #
# Crear lead desde el estudio de pensión sin lead (CRM-PROD-AJUSTES-A-1, AC-2/AC-3)
# --------------------------------------------------------------------------- #


def _catalogo_crear_lead(service: Any, metodo: str) -> list[dict[str, str]]:
    """Catálogo activo para el modal «Crear lead», tolerante a services de prueba."""
    fn = getattr(service, metodo, None)
    if fn is None:
        return []
    try:
        return [{"id": str(item["id"]), "nombre": str(item["nombre"])} for item in fn()]
    except Exception:
        return []


def _float_opcional(value: Any) -> float | None:
    if value is None:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def _crear_lead_context(request: Request, fv: Mapping[str, Any]) -> dict[str, Any]:
    """Catálogos y precarga del modal «Crear lead» (AC-2)."""
    service = _resolve_service(request)
    saldo_uf = _float_opcional(fv.get("saldo_uf"))
    valor_uf = _float_opcional(fv.get("valor_uf"))
    saldo_afp_sugerido = ""
    if saldo_uf is not None and valor_uf is not None:
        saldo_afp_sugerido = str(round(saldo_uf * valor_uf))
    genero_sugerido = {"H": "Masculino", "M": "Femenino"}.get(
        str(fv.get("causante_sexo") or "").strip(), ""
    )
    return {
        "crear_lead_catalogo_genero": _catalogo_crear_lead(service, "get_catalogo_genero"),
        "crear_lead_catalogo_estado_civil": _catalogo_crear_lead(
            service, "get_catalogo_estado_civil"
        ),
        "crear_lead_catalogo_afp": _catalogo_crear_lead(service, "get_catalogo_afp"),
        "crear_lead_saldo_afp_sugerido": saldo_afp_sugerido,
        "crear_lead_genero_sugerido": genero_sugerido,
    }


def _uuid_crear_lead(value: Any, label: str) -> UUID:
    raw = str(value or "").strip()
    if not raw:
        raise ValueError(f"Debes seleccionar {label}.")
    try:
        return UUID(raw)
    except ValueError:
        raise ValueError(f"Debes seleccionar un {label} válido.") from None


def _parse_crear_lead_request(raw: Mapping[str, Any]) -> RegistrarSolicitudRequest:
    """Construye y valida el agregado del lead referido reutilizando los modelos canónicos."""
    nacimiento = _fecha_desde_valor(raw.get("fecha_nacimiento"))
    if nacimiento is None:
        raise ValueError("Debes indicar una fecha de nacimiento válida.")
    saldo_raw = str(raw.get("saldo_afp") or "").strip()
    if not saldo_raw:
        raise ValueError("Debes indicar el saldo AFP.")
    try:
        saldo_afp = Decimal(saldo_raw.replace("$", "").replace(",", "").strip())
    except Exception:
        raise ValueError("Saldo debe ser numérico.") from None
    return RegistrarSolicitudRequest(
        persona=PersonaData(
            rut=str(raw.get("rut") or ""),
            nombre_completo=str(raw.get("nombre_completo") or ""),
            email=str(raw.get("email") or ""),
            telefono=str(raw.get("telefono") or ""),
            fecha_nacimiento=nacimiento,
        ),
        solicitud=SolicitudData(
            genero_id=_uuid_crear_lead(raw.get("genero_id"), "el género"),
            estado_civil_id=_uuid_crear_lead(raw.get("estado_civil_id"), "el estado civil"),
            afp_id=_uuid_crear_lead(raw.get("afp_id"), "la AFP"),
            saldo_afp=saldo_afp,
            comentarios=raw.get("comentarios") or None,
        ),
        consentimientos=ConsentimientosData(
            acepta_terminos=bool(raw.get("acepta_terminos")),
            acepta_politica_privacidad=bool(raw.get("acepta_politica_privacidad")),
            finalidad_contacto=bool(raw.get("finalidad_contacto")),
        ),
    )


def _estudio_en_curso_validar(
    form: Mapping[str, Any],
    condiciones: list[CondicionesEstudio],
    fecha_simulacion: date,
) -> dict[str, Any]:
    """Valida las simulaciones en curso reutilizando el flujo «Guardar estudio» (F-1).

    Reconstruye los datos fijos con ``_parse_sin_lead_cliente_form`` y ``_parse_simulador_form``
    (los mismos validadores del flujo guardar, no un re-parseo a mano de los campos ocultos),
    revalida la huella contra ``huella_datos_fijos`` y recalcula las filas con
    ``_recalcular_estudio``. Devuelve los datos listos para persistir y las filas para un 422.

    Lanza ``ValidationError`` (causante o datos fijos inválidos), ``ValueError`` (huella inválida
    o distinta) o ``SimulacionInvalidaError`` (filas no recalculables).
    """
    cliente = _parse_sin_lead_cliente_form(form)
    simulador_form = _parse_simulador_form(form, tasa_opcional=True)
    causante = _causante_desde_cliente(cliente)
    conyuge, hijos = _conyuge_e_hijos(simulador_form)
    datos_fijos = datos_fijos_desde(
        saldo_uf=simulador_form.saldo_uf,
        valor_uf=simulador_form.valor_uf,
        causante=causante,
        conyuge=conyuge,
        hijos=hijos,
    )
    huella_enviada = str(form.get("estudio_huella") or "").strip()
    if not _huella_valida(huella_enviada):
        raise ValueError(_ESTUDIO_INVALIDO)
    if huella_enviada != huella_datos_fijos(datos_fijos):
        raise ValueError(_ESTUDIO_DATOS_FIJOS)
    filas = _recalcular_estudio(
        condiciones, fecha_simulacion, simulador_form, causante, conyuge, hijos
    )
    return {
        "datos_fijos": datos_fijos,
        "simulaciones": _condiciones_a_dicts(condiciones),
        "estudio_filas": _estudio_display(filas),
    }


def _estudio_filas_en_curso(
    form: Mapping[str, Any],
    condiciones: list[CondicionesEstudio],
    fecha_simulacion: date,
) -> list[dict[str, Any]]:
    """Filas del estudio para mostrar en el 422: recalculadas, o solo condiciones si no."""
    if not condiciones:
        return []
    try:
        return cast(
            list[dict[str, Any]],
            _estudio_en_curso_validar(form, condiciones, fecha_simulacion)["estudio_filas"],
        )
    except (ValidationError, ValueError):
        return _estudio_display_condiciones(condiciones)


def _crear_lead_error_render(request: Request, form: Mapping[str, Any], errores: list[str]):
    """Reabre el modal «Crear lead» con 422, los datos conservados y las simulaciones visibles."""
    raw = str(form.get("estudio") or "").strip()
    try:
        condiciones = parse_estudio(form.get("estudio"))
    except EstudioInvalidoError:
        condiciones = []
    fecha_simulacion = datetime.now(CRM_TZ).date()
    estudio: dict[str, Any] = {
        "estudio_json": raw or "[]",
        "estudio_huella": str(form.get("estudio_huella") or "").strip(),
        "estudio_id": str(form.get("estudio_id") or "").strip(),
        "estudio_filas": _estudio_filas_en_curso(form, condiciones, fecha_simulacion),
        "estudio_aviso": None,
        "estudio_no_vacio": raw not in ("", "[]"),
        "estudio_no_guardado": raw not in ("", "[]")
        and not str(form.get("estudio_id") or "").strip(),
        "estudio_abierto_editable": False,
    }
    return _render_simulador(
        request,
        "",
        None,
        form,
        fecha_simulacion=fecha_simulacion,
        status_code=422,
        sin_lead=True,
        estudio=estudio,
        crear_lead_errores=errores,
        crear_lead_abierto=True,
    )


@router.post("/simulador/crear-lead")
async def simulador_crear_lead(request: Request):
    user = _require_web_user(request)
    if user is None:
        return RedirectResponse(url="/login", status_code=307)
    if not SimuladorService.can_simulate_sin_lead(user):
        return PlainTextResponse(_NO_AUTORIZADO, status_code=403)

    form = await request.form()
    if not _validate_csrf_token(request, str(form.get("csrf_token") or "")):
        return PlainTextResponse(
            "La sesion de seguridad ha expirado. Recarga la pagina e intenta nuevamente.",
            status_code=403,
        )

    try:
        lead_request = _parse_crear_lead_request(form)
        condiciones = parse_estudio(form.get("estudio"))
    except ValidationError as exc:
        return _crear_lead_error_render(request, form, _validation_error_messages(exc))
    except EstudioInvalidoError:
        return _crear_lead_error_render(request, form, [_ESTUDIO_INVALIDO])
    except ValueError as exc:
        return _crear_lead_error_render(request, form, [str(exc)])

    estudio_id = _estudio_id_desde(form)
    fecha_simulacion = datetime.now(CRM_TZ).date()
    datos_fijos: dict[str, Any] | None = None
    simulaciones: list[dict[str, Any]] | None = None
    if estudio_id is None and condiciones:
        # Simulaciones en curso: revalidarlas como el flujo «Guardar estudio» (F-1). Si los
        # datos fijos o la huella no son válidos, se reabre el modal con 422 y el estudio visible.
        try:
            validado = _estudio_en_curso_validar(form, condiciones, fecha_simulacion)
        except ValidationError as exc:
            return _crear_lead_error_render(request, form, _validation_error_messages(exc))
        except ValueError as exc:
            return _crear_lead_error_render(request, form, [str(exc)])
        datos_fijos = validado["datos_fijos"]
        simulaciones = validado["simulaciones"]

    service = _resolve_service(request)
    try:
        response = await run_in_threadpool(
            service.registrar_lead_referido_desde_estudio,
            lead_request,
            actor=user,
            estudio_id=estudio_id,
            datos_fijos=datos_fijos,
            simulaciones=simulaciones,
        )
    except ValueError as exc:
        return _crear_lead_error_render(request, form, [str(exc)])
    except Exception:
        return _crear_lead_error_render(
            request, form, ["No fue posible crear el lead. Intenta nuevamente."]
        )

    _set_flash(request, "Lead creado correctamente.")
    return RedirectResponse(url=f"/leads/{response.id_lead}", status_code=303)
