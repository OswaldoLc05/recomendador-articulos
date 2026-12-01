"""
Demostraciones del manejo de concurrencia (se usan en la página Concurrencia).

PostgreSQL
  1. Bloqueo pesimista: SELECT ... FOR UPDATE. La sesión B espera a que A termine.
  2. Carrera: N calificaciones simultáneas; los contadores quedan exactos
     (sin "lost update") gracias al bloqueo de fila.
  3. Optimista: dos usuarios editan la misma versión; el segundo recibe conflicto.
MongoDB
  4. Optimista con campo `version`: el segundo update no encuentra la versión
     y no sobrescribe.
"""
import random
import threading
import time

from gg import mongo, pg


def bloqueo_pesimista(rol: str, articulo_id: int, usuario_b: int, segundos: float = 3.0):
    eventos = []
    inicio = time.perf_counter()
    t = lambda: round(time.perf_counter() - inicio, 2)

    def sesion_a():
        with pg.conectar(rol) as conn:
            with conn.transaction():
                conn.execute("SELECT id FROM articulos WHERE id = %s FOR UPDATE", (articulo_id,))
                eventos.append((t(), "A", "Bloqueó la fila del artículo (SELECT … FOR UPDATE)"))
                time.sleep(segundos)
                eventos.append((t(), "A", "COMMIT: libera el bloqueo"))

    def sesion_b():
        time.sleep(0.5)
        eventos.append((t(), "B", "Intenta calificar el mismo artículo…"))
        promedio = pg.calificar(rol, usuario_b, articulo_id, random.randint(3, 5))
        eventos.append((t(), "B", f"Terminó después de esperar. Nuevo promedio: {promedio}"))

    hilos = [threading.Thread(target=sesion_a), threading.Thread(target=sesion_b)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    return sorted(eventos)


def carrera_calificaciones(rol: str, articulo_id: int, usuarios: list[int]):
    errores = []

    def calificar(u):
        try:
            pg.calificar(rol, u, articulo_id, random.randint(1, 5))
        except Exception as e:  # noqa: BLE001
            errores.append(str(e))

    hilos = [threading.Thread(target=calificar, args=(u,)) for u in usuarios]
    inicio = time.perf_counter()
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    duracion = round(time.perf_counter() - inicio, 2)

    fila = pg.uno(rol, """
        SELECT a.total_calificaciones AS contador_total, a.suma_calificaciones AS contador_suma,
               (SELECT COUNT(*) FROM calificaciones c WHERE c.articulo_id = a.id) AS real_total,
               (SELECT COALESCE(SUM(estrellas), 0) FROM calificaciones c WHERE c.articulo_id = a.id) AS real_suma
        FROM articulos a WHERE a.id = %s""", (articulo_id,))
    fila["consistente"] = (fila["contador_total"] == fila["real_total"]
                           and fila["contador_suma"] == fila["real_suma"])
    fila["hilos"] = len(usuarios)
    fila["segundos"] = duracion
    fila["errores"] = errores
    return fila


def optimista_postgres(rol: str, articulo_id: int):
    art = pg.obtener_articulo(rol, articulo_id)
    v = art["version"]
    a = pg.actualizar_articulo(rol, articulo_id, art["titulo"], art["tipo"], v)
    b = pg.actualizar_articulo(rol, articulo_id, art["titulo"], art["tipo"], v)
    nueva = pg.obtener_articulo(rol, articulo_id)["version"]
    return {"version_leida": v, "guardo_A": a, "guardo_B": b, "version_final": nueva}


def optimista_mongo(rol: str, articulo_id: int):
    doc = mongo.obtener_contenido(rol, articulo_id)
    v = doc["version"]
    a = mongo.actualizar_contenido(rol, articulo_id, doc["cuerpo"], doc.get("etiquetas", []), v)
    b = mongo.actualizar_contenido(rol, articulo_id, doc["cuerpo"], doc.get("etiquetas", []), v)
    nueva = mongo.obtener_contenido(rol, articulo_id)["version"]
    return {"version_leida": v, "guardo_A": a, "guardo_B": b, "version_final": nueva}
