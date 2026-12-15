"""Carga de los usuarios actuales del CRM en ``tpi.usuarios`` (AC-3 de CRM-USUARIOS-1-MIGRACION). Herramienta del HUMANO.

Nunca la corre el Harness: el Harness no puede leer AUTH_USERS_JSON. Lee la configuracion de
autenticacion vigente (secreto ``tpi/dev/auth-users``), la valida con el MISMO parser que usa la
aplicacion (``app.auth.simple_dev._parse_users``) y carga en ``tpi.usuarios`` a los usuarios
conservando su huella Argon2id tal cual. Nunca imprime hashes, claves ni el JSON del secreto.

Por defecto solo SIMULA (muestra el plan y no escribe nada); con ``--ejecutar`` pide escribir una
frase exacta y recien ahi inserta. Es idempotente: un usuario ya cargado (por ``usuario`` sin
distinguir mayusculas) se omite y repetir la carga no duplica.

La migracion 013 debe estar aplicada (tabla ``tpi.usuarios``). Los ``advisor_id`` de la configuracion
referencian a ``tpi.asesores(id_asesor)``: los asesores deben existir antes (los deja
``scripts/dev_usuarios.py asesores`` y ``socios``). El destino debe ser DEV por el tunel (host local,
usuario ``tpi_admin``, base ``tpi``).

Uso (desde la carpeta del repo, con el entorno del proyecto):
  python scripts/load_usuarios.py --port 5433            # simulacion
  python scripts/load_usuarios.py --port 5433 --ejecutar # aplica
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from typing import Any

sys.path.insert(0, os.getcwd())

from app.auth.simple_dev import AuthConfigurationError, _parse_users  # noqa: E402
from app.config import clear_settings_cache, get_settings  # noqa: E402
from app.database import get_db_connection  # noqa: E402

# Nombre del secreto en AWS Secrets Manager (no es un valor secreto: es la ruta/id).
AUTH_USERS_STORE = "tpi/dev/auth-users"
CUENTA_DEV = "821656895812"
HOSTS_LOCALES = ("localhost", "127.0.0.1", "::1")
USUARIO_ADMIN = "tpi_admin"
BASE_DEV = "tpi"
FRASE = "CARGAR USUARIOS DEV"


# --------------------------------------------------------------------------------------
# Datos de los usuarios a cargar (puro: sin AWS ni base de datos)
# --------------------------------------------------------------------------------------
def serializar(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def usuarios_a_cargar(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Filas para ``tpi.usuarios`` (sin imprimir la huella). Valida con el parser real de la app."""
    try:
        usuarios = _parse_users(serializar(payload))
    except AuthConfigurationError as exc:
        raise ValueError(f"la app rechazaria el secreto: {exc}") from exc

    filas: list[dict[str, Any]] = []
    for configurado in usuarios.values():
        usuario = configurado.user
        filas.append(
            {
                "usuario": usuario.username,
                "nombre": usuario.display_name,
                "rol": usuario.role,
                "advisor_id": str(usuario.advisor_id) if usuario.advisor_id is not None else None,
                "password_hash": configurado.password_hash,
            }
        )
    return filas


# --------------------------------------------------------------------------------------
# AWS (CLI del humano)
# --------------------------------------------------------------------------------------
def aws(args: list[str], profile: str, region: str) -> Any:
    cmd = ["aws", *args, "--profile", profile, "--region", region, "--output", "json"]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"aws {' '.join(args[:2])} fallo: {res.stderr.strip()[:300]}")
    return json.loads(res.stdout) if res.stdout.strip() else {}


def verificar_cuenta(profile: str, region: str) -> None:
    cuenta = aws(["sts", "get-caller-identity"], profile, region).get("Account")
    if cuenta != CUENTA_DEV:
        raise RuntimeError(f"La cuenta AWS es {cuenta} y se esperaba {CUENTA_DEV}.")


def leer_secreto(secreto: str, profile: str, region: str) -> dict[str, Any]:
    respuesta = aws(["secretsmanager", "get-secret-value", "--secret-id", secreto], profile, region)
    payload = json.loads(respuesta["SecretString"])
    return payload


# --------------------------------------------------------------------------------------
# Base de datos (destino DEV por el tunel)
# --------------------------------------------------------------------------------------
def guardas_db(port: int | None) -> Any:
    """La configuracion de la base si el destino es DEV por el tunel; si no, lanza ValueError."""
    if port is not None:
        os.environ["DATABASE_PORT"] = str(port)
        clear_settings_cache()
    config = get_settings().database_config
    print(f"Destino: {config.safe_summary()}")
    problemas = []
    if config.host not in HOSTS_LOCALES:
        problemas.append("el host no es local: solo se llega a DEV por el tunel")
    if config.user != USUARIO_ADMIN:
        problemas.append(f"el usuario debe ser {USUARIO_ADMIN} (es {config.user})")
    if config.database != BASE_DEV:
        problemas.append(f"la base debe ser '{BASE_DEV}' (es '{config.database}')")
    if problemas:
        raise ValueError("; ".join(problemas))
    return config


def usuario_existente(cur: Any, usuario: str) -> bool:
    cur.execute(
        "SELECT EXISTS (SELECT 1 FROM tpi.usuarios WHERE lower(usuario) = lower(%s)) AS existe",
        (usuario,),
    )
    return bool(cur.fetchone()["existe"])


def insertar_usuario(cur: Any, fila: dict[str, Any]) -> None:
    cur.execute(
        """
        INSERT INTO tpi.usuarios
            (usuario, nombre, password_hash, rol, id_asesor, activo, debe_cambiar_clave, creado_por)
        VALUES
            (%s, %s, %s, %s, %s, TRUE, FALSE, current_user)
        """,
        (fila["usuario"], fila["nombre"], fila["password_hash"], fila["rol"], fila["advisor_id"]),
    )


def confirmar(ejecutar: bool) -> bool:
    if not ejecutar:
        print("\nSimulacion: no se escribio nada. Agrega --ejecutar para aplicar.")
        return False
    if input(f"\nPara continuar escribe exactamente: {FRASE}\n> ").strip() != FRASE:
        print("La frase no coincide. No se toco nada.", file=sys.stderr)
        return False
    return True


# --------------------------------------------------------------------------------------
def cmd_cargar(args: argparse.Namespace) -> int:
    guardas_db(args.port)
    verificar_cuenta(args.profile, args.region)
    payload = leer_secreto(args.secreto, args.profile, args.region)
    filas = usuarios_a_cargar(payload)

    with get_db_connection(operation="load_usuarios_cargar") as conn:
        with conn.cursor() as cur:
            existentes = {f["usuario"]: usuario_existente(cur, f["usuario"]) for f in filas}
            print(f"\nUsuarios de la configuracion: {len(filas)} (sin huellas)")
            print(f"  {'usuario':<28} {'nombre':<30} {'rol':<12} {'asesor':<8} estado")
            for f in sorted(filas, key=lambda f: (f["rol"], f["usuario"])):
                estado = "ya existe" if existentes[f["usuario"]] else "se cargara"
                asesor = "si" if f["advisor_id"] else "no"
                print(f"  {f['usuario']:<28} {f['nombre']:<30} {f['rol']:<12} {asesor:<8} {estado}")
            faltan = [f for f in filas if not existentes[f["usuario"]]]
            if not faltan:
                print("\nNada que hacer: todos los usuarios ya estan cargados.")
                return 0
            if not confirmar(args.ejecutar):
                return 0
            for f in faltan:
                insertar_usuario(cur, f)
        conn.commit()
    print(f"\nListo: {len(faltan)} usuario(s) cargados (huella conservada, sin duplicar).")
    return 0


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Carga los usuarios del CRM en tpi.usuarios (humano).")
    p.add_argument("--secreto", default=AUTH_USERS_STORE)
    p.add_argument("--profile", default="tpi-dev")
    p.add_argument("--region", default="us-east-2")
    p.add_argument("--port", type=int, default=None, help="puerto de la base (tunel a DEV: 5433)")
    p.add_argument("--ejecutar", action="store_true")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        return cmd_cargar(args)
    except (ValueError, RuntimeError) as exc:
        print(f"DETENIDO: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
