"""
Acceso a PostgreSQL (Neon) con el driver oficial psycopg 3.

- Cada operación abre una conexión con el usuario del rol activo (app_admin,
  app_editor o app_lector), por TLS (sslmode=require).
- Todas las consultas son parametrizadas (%s): evitan inyección SQL.
- `with conn.transaction()` agrupa varias sentencias en una transacción ACID:
  si algo falla, PostgreSQL hace ROLLBACK de todo.
"""
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

from gg.config import pg_url


@contextmanager
def conectar(rol: str):
    conn = psycopg.connect(pg_url(rol), row_factory=dict_row, connect_timeout=15,
                           application_name=f"gamegraph-{rol}")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def consultar(rol: str, sql: str, params=None):
    with conectar(rol) as conn:
        return conn.execute(sql, params).fetchall()


def uno(rol: str, sql: str, params=None):
    filas = consultar(rol, sql, params)
    return filas[0] if filas else None


# ------------------------------------------------------- AUTENTICACIÓN ---
def login(email: str, password: str):
    """Valida con la función SECURITY DEFINER; ningún rol puede leer password_hash."""
    return uno("lector", "SELECT * FROM verificar_login(%s, %s)", (email.strip(), password))


# ------------------------------------------------------------- LECTURA ---
def conteos(rol: str):
    return uno(rol, """
        SELECT (SELECT COUNT(*) FROM usuarios)        AS usuarios,
               (SELECT COUNT(*) FROM juegos)          AS juegos,
               (SELECT COUNT(*) FROM articulos)       AS articulos,
               (SELECT COUNT(*) FROM calificaciones)  AS calificaciones
    """)


def listar_articulos(rol: str, juego_id=None):
    if juego_id:
        return consultar(rol, """
            SELECT v.* FROM v_articulos_resumen v
            JOIN articulos a ON a.id = v.id
            WHERE a.juego_id = %s ORDER BY v.id""", (juego_id,))
    return consultar(rol, "SELECT * FROM v_articulos_resumen ORDER BY id")


def obtener_articulo(rol: str, articulo_id: int):
    return uno(rol, """
        SELECT a.id, a.titulo, a.tipo, a.autor_id, a.juego_id, a.version,
               a.fecha_publicacion, u.nombre AS autor, j.nombre AS juego
        FROM articulos a
        JOIN usuarios u ON u.id = a.autor_id
        JOIN juegos   j ON j.id = a.juego_id
        WHERE a.id = %s""", (articulo_id,))


def listar_juegos(rol: str):
    return consultar(rol, "SELECT id, nombre, genero, plataforma FROM juegos ORDER BY nombre")


def mi_calificacion(rol: str, usuario_id: int, articulo_id: int):
    fila = uno(rol, "SELECT estrellas FROM calificaciones WHERE usuario_id = %s AND articulo_id = %s",
               (usuario_id, articulo_id))
    return fila["estrellas"] if fila else None


def recomendaciones(rol: str, usuario_id: int, limite: int = 5):
    """Filtrado colaborativo: lo que calificaron alto usuarios que leyeron lo mismo que yo."""
    return consultar(rol, """
        WITH mios AS (
            SELECT articulo_id FROM calificaciones WHERE usuario_id = %(u)s
        ), similares AS (
            SELECT DISTINCT c.usuario_id
            FROM calificaciones c JOIN mios m USING (articulo_id)
            WHERE c.usuario_id <> %(u)s
        )
        SELECT v.id, v.titulo, v.juego,
               COUNT(*) AS usuarios_similares,
               ROUND(AVG(c.estrellas), 1) AS promedio_similares
        FROM calificaciones c
        JOIN similares s USING (usuario_id)
        JOIN v_articulos_resumen v ON v.id = c.articulo_id
        WHERE c.articulo_id NOT IN (SELECT articulo_id FROM mios)
          AND c.articulo_id NOT IN (SELECT id FROM articulos WHERE autor_id = %(u)s)
        GROUP BY v.id, v.titulo, v.juego
        ORDER BY usuarios_similares DESC, promedio_similares DESC
        LIMIT %(lim)s""", {"u": usuario_id, "lim": limite})


# ---------------------------------------------------------- ESCRITURA ---
def calificar(rol: str, usuario_id: int, articulo_id: int, estrellas: int):
    """La función bloquea la fila del artículo (SELECT ... FOR UPDATE)."""
    return uno(rol, "SELECT calificar_articulo(%s, %s, %s) AS promedio",
               (usuario_id, articulo_id, estrellas))["promedio"]


def actualizar_articulo(rol: str, articulo_id: int, titulo: str, tipo: str, version: int) -> bool:
    """Concurrencia optimista: False si otro usuario guardó antes (versión distinta)."""
    return uno(rol, "SELECT actualizar_articulo(%s, %s, %s, %s) AS ok",
               (articulo_id, titulo, tipo, version))["ok"]


# ---------------------------------------------------- USUARIOS (admin) ---
def listar_usuarios(rol: str):
    return consultar(rol, "SELECT id, nombre, email, rol, pais, activo FROM usuarios ORDER BY id")


def crear_usuario(rol: str, nombre: str, email: str, password: str, rol_usuario: str, pais: str):
    return uno(rol, """
        INSERT INTO usuarios (nombre, email, password_hash, rol, pais)
        VALUES (%s, lower(%s), crypt(%s, gen_salt('bf')), %s, %s)
        RETURNING id""", (nombre, email, password, rol_usuario, pais))


def actualizar_usuario(rol: str, usuario_id: int, rol_usuario: str, activo: bool):
    return uno(rol, "UPDATE usuarios SET rol = %s, activo = %s WHERE id = %s RETURNING id",
               (rol_usuario, activo, usuario_id))


def eliminar_usuario(rol: str, usuario_id: int):
    """Devuelve los ids de los artículos borrados en cascada (para limpiar MongoDB)."""
    with conectar(rol) as conn:
        with conn.transaction():
            ids = [r["id"] for r in conn.execute(
                "SELECT id FROM articulos WHERE autor_id = %s", (usuario_id,)).fetchall()]
            conn.execute("DELETE FROM usuarios WHERE id = %s", (usuario_id,))
    return ids


# -------------------------------------------------- CONEXIÓN Y EFICIENCIA ---
def info_conexion(rol: str):
    return uno(rol, """
        SELECT current_user AS usuario,
               current_database() AS base,
               split_part(version(), ' on ', 1) AS version,
               (SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()) AS ssl,
               (SELECT version FROM pg_stat_ssl WHERE pid = pg_backend_pid()) AS tls,
               inet_server_addr()::text AS ip_servidor,
               now() AS hora_servidor""")


def explicar(rol: str, sql: str, params=None, forzar_indices: bool = False):
    """EXPLAIN ANALYZE para mostrar el plan de ejecución (uso de índices y tiempo)."""
    with conectar(rol) as conn:
        with conn.transaction():
            if forzar_indices:
                conn.execute("SET LOCAL enable_seqscan = off")
            filas = conn.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql, params).fetchall()
    return "\n".join(f["QUERY PLAN"] for f in filas)
