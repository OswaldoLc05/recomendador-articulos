"""
Acceso a MongoDB Atlas con el driver oficial PyMongo.

- Un MongoClient por rol (app_admin_mongo, app_editor_mongo, app_lector_mongo);
  el cliente mantiene su propio pool de conexiones TLS (mongodb+srv).
- Concurrencia optimista en `contenidos`: cada documento tiene un campo
  `version`; solo se actualiza si la versión no cambió desde que se leyó.
- Escritura con writeConcern "majority": la confirmación llega cuando la
  mayoría del replica set ya guardó el cambio.
"""
from datetime import datetime, timezone

from pymongo import DESCENDING, MongoClient
from pymongo.write_concern import WriteConcern

from gg.config import mongo_url

_clientes = {}


def cliente(rol: str) -> MongoClient:
    if rol not in _clientes:
        _clientes[rol] = MongoClient(mongo_url(rol), serverSelectionTimeoutMS=15000,
                                     appname=f"gamegraph-{rol}",
                                     w="majority", retryWrites=True)
    return _clientes[rol]


def db(rol: str):
    return cliente(rol).get_database("gamegraph", write_concern=WriteConcern("majority"))


def ahora():
    return datetime.now(timezone.utc)


# ---------------------------------------------------------- CONTENIDOS ---
def obtener_contenido(rol: str, articulo_id: int):
    return db(rol).contenidos.find_one({"articulo_id": articulo_id}, {"_id": 0})


def actualizar_contenido(rol: str, articulo_id: int, cuerpo: str, etiquetas: list, version: int) -> bool:
    """Concurrencia optimista: el filtro incluye la versión que vio el usuario."""
    r = db(rol).contenidos.update_one(
        {"articulo_id": articulo_id, "version": version},
        {"$set": {"cuerpo": cuerpo, "etiquetas": etiquetas},
         "$inc": {"version": 1},
         "$currentDate": {"actualizado_en": True}})
    return r.modified_count == 1


def buscar(rol: str, texto: str, limite: int = 10):
    """Búsqueda de texto completo con el índice tx_busqueda."""
    return list(db(rol).contenidos.find(
        {"$text": {"$search": texto}},
        {"_id": 0, "articulo_id": 1, "tipo": 1, "etiquetas": 1, "score": {"$meta": "textScore"}}
    ).sort([("score", {"$meta": "textScore"})]).limit(limite))


def conteos(rol: str):
    d = db(rol)
    return {c: d[c].estimated_document_count() for c in ("contenidos", "comentarios", "bitacora")}


# --------------------------------------------------------- COMENTARIOS ---
def listar_comentarios(rol: str, articulo_id: int):
    return list(db(rol).comentarios.find({"articulo_id": articulo_id})
                .sort("fecha", DESCENDING).limit(50))


def agregar_comentario(rol: str, articulo_id: int, usuario_id: int, autor: str, texto: str):
    return db(rol).comentarios.insert_one({
        "articulo_id": articulo_id, "usuario_id": usuario_id, "autor": autor,
        "texto": texto.strip(), "likes": 0, "fecha": ahora()}).inserted_id


def eliminar_comentario(rol: str, comentario_id):
    return db(rol).comentarios.delete_one({"_id": comentario_id}).deleted_count


def mas_comentados(rol: str, limite: int = 5):
    """Pipeline de agregación: artículos con más comentarios y likes."""
    return list(db(rol).comentarios.aggregate([
        {"$group": {"_id": "$articulo_id", "comentarios": {"$sum": 1}, "likes": {"$sum": "$likes"}}},
        {"$sort": {"comentarios": -1, "likes": -1}},
        {"$limit": limite},
        {"$project": {"_id": 0, "articulo_id": "$_id", "comentarios": 1, "likes": 1}},
    ]))


# ------------------------------------------------------------ BITÁCORA ---
def registrar(rol: str, usuario_id: int, accion: str, detalle: dict | None = None, session=None):
    db(rol).bitacora.insert_one({"usuario_id": usuario_id, "accion": accion,
                                 "detalle": detalle or {}, "fecha": ahora()}, session=session)


def ultima_actividad(rol: str, limite: int = 15):
    return list(db(rol).bitacora.find({}, {"_id": 0}).sort("fecha", DESCENDING).limit(limite))


# ---------------------------------------------- CONEXIÓN Y EFICIENCIA ---
def info_conexion(rol: str):
    c = cliente(rol)
    estado = c.admin.command("connectionStatus")
    usuario = estado["authInfo"]["authenticatedUsers"]
    roles = estado["authInfo"]["authenticatedUserRoles"]
    inicio = datetime.now()
    c.admin.command("ping")
    latencia = (datetime.now() - inicio).total_seconds() * 1000
    return {
        "usuario": usuario[0]["user"] if usuario else "?",
        "roles": ", ".join(f"{r['role']}@{r['db']}" for r in roles),
        "servidor": "%s:%s" % c.address if c.address else "?",
        "version": c.server_info().get("version", "?"),
        "tls": "sí (mongodb+srv)",
        "latencia_ms": round(latencia, 1),
    }


def explicar_busqueda(rol: str, articulo_id: int):
    plan = db(rol).contenidos.find({"articulo_id": articulo_id}).explain()
    ganador = plan["queryPlanner"]["winningPlan"]
    etapas = []
    while ganador:
        etapas.append(ganador.get("stage", "?") + (f" ({ganador['indexName']})" if "indexName" in ganador else ""))
        ganador = ganador.get("inputStage")
    stats = plan.get("executionStats", {})
    return {"etapas": " ← ".join(etapas),
            "documentos_examinados": stats.get("totalDocsExamined"),
            "tiempo_ms": stats.get("executionTimeMillis")}
