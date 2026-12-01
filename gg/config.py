"""
Configuración de conexiones remotas.

La app nunca usa el usuario dueño de la base. Según el rol con el que inicia
sesión la persona (admin, editor o lector), se conecta a PostgreSQL y a MongoDB
con el usuario de base de datos de ese mismo rol (mínimo privilegio).
Las credenciales viven en el archivo .env, que no se sube a GitHub.
"""
import os
from urllib.parse import quote, urlsplit, urlunsplit

from dotenv import load_dotenv

load_dotenv()

ROLES = ("admin", "editor", "lector")


def _con_credenciales(url_base: str, usuario: str, password: str) -> str:
    """Reemplaza usuario y contraseña de una URL de conexión conservando host y opciones."""
    partes = urlsplit(url_base)
    host = partes.netloc.split("@", 1)[-1]
    credenciales = f"{quote(usuario, safe='')}:{quote(password, safe='')}"
    return urlunsplit((partes.scheme, f"{credenciales}@{host}", partes.path, partes.query, partes.fragment))


def _variable(nombre: str) -> str:
    valor = os.getenv(nombre)
    if not valor:
        raise RuntimeError(f"Falta la variable {nombre} en el archivo .env")
    return valor


def pg_url(rol: str) -> str:
    """URL de PostgreSQL (Neon) con el usuario app_<rol>."""
    return _con_credenciales(_variable("PG_URL"), f"app_{rol}", _variable(f"PG_PASS_{rol.upper()}"))


def mongo_url(rol: str) -> str:
    """URL de MongoDB Atlas con el usuario app_<rol>_mongo."""
    return _con_credenciales(_variable("MONGO_URL"), f"app_{rol}_mongo", _variable(f"MONGO_PASS_{rol.upper()}"))


def pg_url_duenio() -> str:
    """URL del dueño de la base: solo la usa el script de respaldo."""
    return _variable("PG_URL")


def mongo_url_duenio() -> str:
    return _variable("MONGO_URL")
