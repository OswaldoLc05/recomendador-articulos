"""
Operaciones que escriben en LAS DOS bases a la vez.

Un artículo vive en dos lugares: sus datos estructurados en PostgreSQL y su
contenido flexible en MongoDB. Para que nunca quede uno sin el otro:

1. Se abre una transacción en PostgreSQL y se inserta el artículo (sin COMMIT).
2. Dentro, se abre una transacción en MongoDB (sesión) y se insertan el
   contenido y la bitácora.
3. Si algo falla en MongoDB, se aborta su transacción y la excepción provoca
   ROLLBACK en PostgreSQL: no queda nada a medias.
4. Si MongoDB confirma pero falla el COMMIT de PostgreSQL, se compensa
   borrando lo escrito en MongoDB (patrón saga / transacción compensatoria).
"""
from gg import mongo, pg


class FalloSimulado(RuntimeError):
    pass


def publicar_articulo(rol, autor_id, titulo, tipo, juego_id, cuerpo, etiquetas, detalles,
                      simular_fallo=False):
    articulo_id = None
    mongo_confirmado = False
    try:
        with pg.conectar(rol) as conn:
            with conn.transaction():
                articulo_id = conn.execute(
                    """INSERT INTO articulos (titulo, tipo, autor_id, juego_id)
                       VALUES (%s, %s, %s, %s) RETURNING id""",
                    (titulo, tipo, autor_id, juego_id)).fetchone()["id"]

                with mongo.cliente(rol).start_session() as sesion:
                    with sesion.start_transaction():
                        mongo.db(rol).contenidos.insert_one({
                            "articulo_id": articulo_id, "tipo": tipo, "cuerpo": cuerpo,
                            "etiquetas": etiquetas, "detalles": detalles,
                            "version": 1, "actualizado_en": mongo.ahora()}, session=sesion)
                        mongo.registrar(rol, autor_id, "publicar_articulo",
                                        {"articulo_id": articulo_id}, session=sesion)
                        if simular_fallo:
                            raise FalloSimulado("Fallo simulado después de escribir en ambas bases")
                mongo_confirmado = True
            # Al salir del bloque se hace COMMIT en PostgreSQL
        return articulo_id
    except Exception:
        if mongo_confirmado and articulo_id is not None:
            mongo.db(rol).contenidos.delete_one({"articulo_id": articulo_id})  # compensación
        raise


def eliminar_articulo(rol, articulo_id, usuario_id):
    """Solo admin: borra en PostgreSQL y en MongoDB (contenido + comentarios)."""
    with pg.conectar(rol) as conn:
        with conn.transaction():
            borrado = conn.execute("DELETE FROM articulos WHERE id = %s RETURNING id",
                                   (articulo_id,)).fetchone()
            if not borrado:
                return False
            with mongo.cliente(rol).start_session() as sesion:
                with sesion.start_transaction():
                    mongo.db(rol).contenidos.delete_one({"articulo_id": articulo_id}, session=sesion)
                    mongo.db(rol).comentarios.delete_many({"articulo_id": articulo_id}, session=sesion)
                    mongo.registrar(rol, usuario_id, "eliminar_articulo",
                                    {"articulo_id": articulo_id}, session=sesion)
    return True


def eliminar_usuario(rol, usuario_id, admin_id):
    """Borra al usuario en PostgreSQL (cascada) y limpia sus datos en MongoDB."""
    articulos = pg.eliminar_usuario(rol, usuario_id)
    d = mongo.db(rol)
    d.contenidos.delete_many({"articulo_id": {"$in": articulos}})
    d.comentarios.delete_many({"$or": [{"articulo_id": {"$in": articulos}}, {"usuario_id": usuario_id}]})
    mongo.registrar(rol, admin_id, "eliminar_usuario", {"usuario_id": usuario_id, "articulos": articulos})
    return articulos
