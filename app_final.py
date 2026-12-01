"""
GameGraph · Proyecto final de Bases de Datos Avanzadas
Interfaz web (Streamlit) que administra PostgreSQL (Neon) y MongoDB (Atlas).

Ejecutar:  streamlit run app_final.py
"""
import subprocess
import sys
from pathlib import Path

import pandas as pd
import psycopg
import streamlit as st
from pymongo.errors import OperationFailure, PyMongoError

from gg import concurrencia, mongo, pg, servicios

st.set_page_config(page_title="GameGraph", page_icon="🎮", layout="wide")
TIPOS = ["reseña", "guía", "noticia"]
NIVEL = {"lector": 1, "editor": 2, "admin": 3}


# ------------------------------------------------------------ UTILIDADES ---
def seguro(funcion, *args, **kwargs):
    """Ejecuta una operación y muestra los errores de permisos de cada base de datos."""
    try:
        return funcion(*args, **kwargs), None
    except psycopg.errors.InsufficientPrivilege as e:
        return None, f"🔒 PostgreSQL negó el permiso: {e.diag.message_primary}"
    except OperationFailure as e:
        if e.code == 13:
            return None, f"🔒 MongoDB negó el permiso: {e.details.get('errmsg', e)}"
        return None, f"MongoDB: {e.details.get('errmsg', e)}"
    except (psycopg.Error, PyMongoError) as e:
        return None, f"Error de base de datos: {e}"


def aviso(texto):
    st.session_state["aviso"] = texto
    st.rerun()


def tabla(filas):
    if filas:
        st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch")
    else:
        st.info("Sin resultados.")


# ----------------------------------------------------------------- LOGIN ---
if "usuario" not in st.session_state:
    st.title("🎮 GameGraph")
    st.caption("Recomendador de artículos de videojuegos · PostgreSQL (Neon) + MongoDB (Atlas)")
    with st.form("login"):
        email = st.text_input("Correo", "stephanie@gamegraph.mx")
        password = st.text_input("Contraseña", type="password")
        if st.form_submit_button("Iniciar sesión", type="primary"):
            usuario, error = seguro(pg.login, email, password)
            if error:
                st.error(error)
            elif not usuario:
                st.error("Correo o contraseña incorrectos.")
            else:
                st.session_state["usuario"] = dict(usuario)
                seguro(mongo.registrar, usuario["rol"], usuario["id"], "inicio_sesion")
                st.rerun()
    st.caption("Usuarios de prueba (contraseña GameGraph2026): stephanie@ (admin) · carlos@ (editor) · valeria@ (lector)")
    st.stop()

yo = st.session_state["usuario"]
ROL = yo["rol"]

# --------------------------------------------------------------- SIDEBAR ---
st.sidebar.title("🎮 GameGraph")
st.sidebar.markdown(f"**{yo['nombre']}** · rol `{ROL}`")
st.sidebar.caption(f"PostgreSQL: `app_{ROL}` · MongoDB: `app_{ROL}_mongo`")
paginas = ["🏠 Inicio", "📰 Artículos", "🔎 Buscar", "🔐 Seguridad", "🌐 Conexión remota", "⚡ Eficiencia"]
if NIVEL[ROL] >= 2:
    paginas[2:2] = ["✍️ Publicar", "⚔️ Concurrencia"]
if ROL == "admin":
    paginas += ["👥 Usuarios", "💾 Respaldos"]
pagina = st.sidebar.radio("Menú", paginas)
if st.sidebar.button("Cerrar sesión"):
    seguro(mongo.registrar, ROL, yo["id"], "cerrar_sesion")
    st.session_state.clear()
    st.rerun()

if "aviso" in st.session_state:
    st.success(st.session_state.pop("aviso"))


# ================================================================ INICIO ===
if pagina == "🏠 Inicio":
    st.title("🏠 Panel general")
    c_pg, e1 = seguro(pg.conteos, ROL)
    c_mg, e2 = seguro(mongo.conteos, ROL)
    st.subheader("PostgreSQL (datos estructurados)")
    if c_pg:
        cols = st.columns(4)
        for col, (k, v) in zip(cols, c_pg.items()):
            col.metric(k.capitalize(), v)
    else:
        st.error(e1)
    st.subheader("MongoDB (contenido flexible)")
    if c_mg:
        cols = st.columns(3)
        for col, (k, v) in zip(cols, c_mg.items()):
            col.metric(k.capitalize(), v)
    else:
        st.error(e2)

    izq, der = st.columns(2)
    with izq:
        st.subheader("⭐ Recomendados para ti")
        st.caption("Filtrado colaborativo en SQL (CTE + JOIN + GROUP BY)")
        filas, e = seguro(pg.recomendaciones, ROL, yo["id"])
        if e:
            st.error(e)
        else:
            tabla(filas)
    with der:
        st.subheader("💬 Más comentados")
        st.caption("Pipeline de agregación en MongoDB ($group, $sort)")
        filas, e = seguro(mongo.mas_comentados, ROL)
        if e:
            st.error(e)
        else:
            tabla(filas)


# ============================================================= ARTÍCULOS ===
elif pagina == "📰 Artículos":
    st.title("📰 Artículos")
    juegos, _ = seguro(pg.listar_juegos, ROL)
    opciones = {0: "Todos"} | {j["id"]: j["nombre"] for j in (juegos or [])}
    filtro = st.selectbox("Filtrar por juego", list(opciones), format_func=opciones.get)
    lista, e = seguro(pg.listar_articulos, ROL, filtro or None)
    if e:
        st.error(e)
        st.stop()
    tabla(lista)
    if not lista:
        st.stop()

    titulos = {a["id"]: f"{a['id']} · {a['titulo']}" for a in lista}
    art_id = st.selectbox("Abrir artículo", list(titulos), format_func=titulos.get)
    art, _ = seguro(pg.obtener_articulo, ROL, art_id)
    contenido, _ = seguro(mongo.obtener_contenido, ROL, art_id)

    st.divider()
    st.header(art["titulo"])
    st.caption(f"{art['tipo']} · {art['juego']} · por {art['autor']} · {art['fecha_publicacion']} "
               f"· versión PG {art['version']} · versión Mongo {contenido['version'] if contenido else '—'}")
    if contenido:
        st.write(contenido["cuerpo"])
        st.caption("Etiquetas: " + ", ".join(contenido.get("etiquetas", [])))
        with st.expander("Detalles propios del tipo (documento MongoDB)"):
            st.json(contenido.get("detalles", {}))

    t_cal, t_com, t_edit, t_del = st.tabs(["⭐ Calificar", "💬 Comentarios", "✏️ Editar", "🗑️ Eliminar"])

    with t_cal:
        actual, _ = seguro(pg.mi_calificacion, ROL, yo["id"], art_id)
        estrellas = st.slider("Tu calificación", 1, 5, actual or 4)
        if st.button("Guardar calificación"):
            prom, e = seguro(pg.calificar, ROL, yo["id"], art_id, estrellas)
            if e:
                st.error(e)
            else:
                seguro(mongo.registrar, ROL, yo["id"], "calificar", {"articulo_id": art_id, "estrellas": estrellas})
                aviso(f"⭐ Calificación guardada. Nuevo promedio: {prom}")

    with t_com:
        with st.form("comentar", clear_on_submit=True):
            texto = st.text_area("Escribe un comentario")
            if st.form_submit_button("Publicar comentario") and texto.strip():
                _, e = seguro(mongo.agregar_comentario, ROL, art_id, yo["id"], yo["nombre"], texto)
                if e:
                    st.error(e)
                else:
                    aviso("💬 Comentario publicado en MongoDB")
        comentarios, e = seguro(mongo.listar_comentarios, ROL, art_id)
        for c in comentarios or []:
            col1, col2 = st.columns([6, 1])
            col1.markdown(f"**{c['autor']}** · {c['fecha']:%Y-%m-%d} · 👍 {c.get('likes', 0)}  \n{c['texto']}")
            if col2.button("Borrar", key=str(c["_id"])):
                _, e = seguro(mongo.eliminar_comentario, ROL, c["_id"])
                if e:
                    st.error(e)
                else:
                    aviso("Comentario eliminado")

    with t_edit:
        st.caption("Concurrencia optimista: se guarda la versión que leíste. Si alguien guardó antes, "
                   "tu cambio se rechaza en lugar de sobrescribir el suyo.")
        clave = f"edit_{art_id}"
        if clave not in st.session_state:  # la versión se "congela" al abrir el formulario
            st.session_state[clave] = {"pg": art["version"], "mongo": contenido["version"] if contenido else None}
        leidas = st.session_state[clave]
        st.caption(f"Versiones leídas → PostgreSQL: {leidas['pg']} · MongoDB: {leidas['mongo']}")
        with st.form("editar"):
            titulo = st.text_input("Título (PostgreSQL)", art["titulo"])
            tipo = st.selectbox("Tipo (PostgreSQL)", TIPOS, index=TIPOS.index(art["tipo"]))
            cuerpo = st.text_area("Cuerpo (MongoDB)", contenido["cuerpo"] if contenido else "")
            etiquetas = st.text_input("Etiquetas separadas por coma (MongoDB)",
                                      ", ".join(contenido.get("etiquetas", [])) if contenido else "")
            if st.form_submit_button("Guardar cambios"):
                ok_pg, e1 = seguro(pg.actualizar_articulo, ROL, art_id, titulo, tipo, leidas["pg"])
                ok_mg, e2 = seguro(mongo.actualizar_contenido, ROL, art_id, cuerpo,
                                   [x.strip() for x in etiquetas.split(",") if x.strip()], leidas["mongo"])
                del st.session_state[clave]
                if e1 or e2:
                    st.error(e1 or e2)
                elif ok_pg and ok_mg:
                    seguro(mongo.registrar, ROL, yo["id"], "editar_articulo", {"articulo_id": art_id})
                    aviso("✅ Cambios guardados en PostgreSQL y MongoDB")
                else:
                    st.warning(f"⚠️ Conflicto de concurrencia: otro usuario modificó el artículo. "
                               f"PostgreSQL guardó: {ok_pg} · MongoDB guardó: {ok_mg}. "
                               "Recarga para ver la versión actual y vuelve a intentar.")

    with t_del:
        st.caption("Transacción en ambas bases: borra la fila en PostgreSQL y el contenido y comentarios en MongoDB.")
        if st.checkbox("Confirmo que quiero eliminar este artículo"):
            if st.button("Eliminar artículo", type="primary"):
                ok, e = seguro(servicios.eliminar_articulo, ROL, art_id, yo["id"])
                if e:
                    st.error(e)
                else:
                    aviso(f"🗑️ Artículo {art_id} eliminado de ambas bases")


# ================================================================ BUSCAR ===
elif pagina == "🔎 Buscar":
    st.title("🔎 Búsqueda de texto completo")
    st.caption("Índice de texto de MongoDB sobre el cuerpo y las etiquetas (idioma español)")
    q = st.text_input("Buscar", "guía principiantes")
    if q:
        filas, e = seguro(mongo.buscar, ROL, q)
        if e:
            st.error(e)
        else:
            tabla(filas)


# ============================================================== PUBLICAR ===
elif pagina == "✍️ Publicar":
    st.title("✍️ Publicar artículo")
    st.caption("Transacción distribuida: PostgreSQL (fila del artículo) + MongoDB (contenido y bitácora).")
    juegos, _ = seguro(pg.listar_juegos, ROL)
    mapa = {j["id"]: j["nombre"] for j in juegos or []}
    with st.form("publicar"):
        titulo = st.text_input("Título")
        tipo = st.selectbox("Tipo", TIPOS)
        juego_id = st.selectbox("Juego", list(mapa), format_func=mapa.get)
        cuerpo = st.text_area("Contenido (mínimo 10 caracteres)")
        etiquetas = st.text_input("Etiquetas separadas por coma")
        st.markdown("**Campos propios del tipo** (MongoDB guarda campos distintos por tipo)")
        extra1 = st.text_input("Reseña: nota del autor (1-10) · Guía: dificultad · Noticia: fuente")
        extra2 = st.text_input("Reseña: pros · Guía: pasos · Noticia: enlace (separa con comas)")
        simular = st.checkbox("🧪 Simular un fallo después de escribir (para demostrar el ROLLBACK)")
        if st.form_submit_button("Publicar", type="primary"):
            lista2 = [x.strip() for x in extra2.split(",") if x.strip()]
            detalles = {"reseña": {"nota_autor": extra1, "pros": lista2},
                        "guía": {"dificultad": extra1, "pasos": lista2},
                        "noticia": {"fuente": extra1, "enlace": extra2}}[tipo]
            if len(titulo.strip()) < 3 or len(cuerpo.strip()) < 10:
                st.error("El título y el contenido son obligatorios (contenido de al menos 10 caracteres).")
            else:
                try:
                    nuevo = servicios.publicar_articulo(
                        ROL, yo["id"], titulo.strip(), tipo, juego_id, cuerpo.strip(),
                        [x.strip() for x in etiquetas.split(",") if x.strip()], detalles, simular)
                    aviso(f"✅ Artículo {nuevo} publicado en PostgreSQL y MongoDB")
                except servicios.FalloSimulado as ex:
                    st.warning(f"↩️ {ex}. Se hizo ROLLBACK en PostgreSQL y ABORT en MongoDB: "
                               "revisa la lista de artículos y verás que no se guardó nada.")
                except Exception as ex:  # noqa: BLE001
                    st.error(f"No se publicó (rollback en ambas bases): {ex}")


# ========================================================== CONCURRENCIA ===
elif pagina == "⚔️ Concurrencia":
    st.title("⚔️ Manejo de concurrencia")
    lista, _ = seguro(pg.listar_articulos, ROL)
    titulos = {a["id"]: f"{a['id']} · {a['titulo']}" for a in lista or []}
    art_id = st.selectbox("Artículo para las pruebas", list(titulos), format_func=titulos.get)

    st.subheader("1. PostgreSQL · Bloqueo pesimista (SELECT … FOR UPDATE)")
    st.caption("La sesión A bloquea la fila 3 segundos; la sesión B intenta calificar y debe esperar.")
    if st.button("Ejecutar prueba de bloqueo"):
        with st.spinner("Dos sesiones compitiendo por la misma fila…"):
            eventos, e = seguro(concurrencia.bloqueo_pesimista, ROL, art_id, yo["id"])
        if e:
            st.error(e)
        else:
            tabla([{"segundo": s, "sesión": q, "evento": ev} for s, q, ev in eventos])

    st.subheader("2. PostgreSQL · 10 calificaciones simultáneas")
    st.caption("10 hilos califican al mismo tiempo. Los contadores del artículo deben coincidir con la tabla.")
    if st.button("Ejecutar carrera"):
        with st.spinner("Lanzando 10 hilos…"):
            r, e = seguro(concurrencia.carrera_calificaciones, ROL, art_id, list(range(1, 11)))
        if e:
            st.error(e)
        else:
            (st.success if r["consistente"] else st.error)(
                f"Consistente: {r['consistente']} · contador {r['contador_total']}/{r['contador_suma']} "
                f"= real {r['real_total']}/{r['real_suma']} · {r['segundos']} s")

    st.subheader("3. PostgreSQL · Concurrencia optimista (columna version)")
    if st.button("Dos usuarios guardan la misma versión (PostgreSQL)"):
        r, e = seguro(concurrencia.optimista_postgres, ROL, art_id)
        if e:
            st.error(e)
        else:
            st.json(r)

    st.subheader("4. MongoDB · Concurrencia optimista (campo version)")
    if st.button("Dos usuarios guardan la misma versión (MongoDB)"):
        r, e = seguro(concurrencia.optimista_mongo, ROL, art_id)
        if e:
            st.error(e)
        else:
            st.json(r)
    st.info("Prueba manual: abre la app en dos navegadores, entra con dos usuarios, abre ✏️ Editar del mismo "
            "artículo en ambos y guarda primero en uno y luego en el otro: el segundo recibe el conflicto.")


# ============================================================= SEGURIDAD ===
elif pagina == "🔐 Seguridad":
    st.title("🔐 Modelo de seguridad")
    st.markdown(f"Estás conectada como **app_{ROL}** (PostgreSQL) y **app_{ROL}_mongo** (MongoDB). "
                "Cada prueba se ejecuta de verdad contra la base; los permisos los aplica el servidor, no la app.")
    pruebas = [
        ("PostgreSQL", "Leer artículos", lambda: pg.consultar(ROL, "SELECT id FROM articulos LIMIT 1")),
        ("PostgreSQL", "Leer contraseñas (password_hash)",
         lambda: pg.consultar(ROL, "SELECT password_hash FROM usuarios LIMIT 1")),
        ("PostgreSQL", "Editar artículos (UPDATE)",
         lambda: pg.consultar(ROL, "UPDATE articulos SET titulo = titulo WHERE id = -1 RETURNING id")),
        ("PostgreSQL", "Borrar usuarios (DELETE)",
         lambda: pg.consultar(ROL, "DELETE FROM usuarios WHERE id = -1 RETURNING id")),
        ("MongoDB", "Leer contenidos (find)", lambda: mongo.db(ROL).contenidos.find_one()),
        ("MongoDB", "Editar contenidos (update)",
         lambda: mongo.db(ROL).contenidos.update_one({"articulo_id": -1}, {"$set": {"x": 1}})),
        ("MongoDB", "Borrar comentarios (delete)",
         lambda: mongo.db(ROL).comentarios.delete_many({"articulo_id": -1})),
    ]
    if st.button("Probar permisos del rol actual", type="primary"):
        resultados = []
        for base, accion, fn in pruebas:
            _, e = seguro(fn)
            resultados.append({"base": base, "acción": accion, "resultado": "✅ Permitido" if not e else "⛔ Denegado",
                               "detalle": e or ""})
        tabla(resultados)
    st.markdown("""
| Rol | PostgreSQL | MongoDB |
|---|---|---|
| lector | SELECT (sin password_hash), calificar vía función | find; insert en comentarios y bitácora |
| editor | + INSERT/UPDATE artículos, calificaciones, seguidores | + insert, update |
| admin | + DELETE y administración de usuarios | readWrite (incluye borrar) |
""")


# ====================================================== CONEXIÓN REMOTA ===
elif pagina == "🌐 Conexión remota":
    st.title("🌐 Conexiones remotas")
    izq, der = st.columns(2)
    with izq:
        st.subheader("PostgreSQL · Neon")
        info, e = seguro(pg.info_conexion, ROL)
        if e:
            st.error(e)
        else:
            st.json({k: str(v) for k, v in info.items()})
    with der:
        st.subheader("MongoDB · Atlas")
        info, e = seguro(mongo.info_conexion, ROL)
        if e:
            st.error(e)
        else:
            st.json(info)


# ============================================================ EFICIENCIA ===
elif pagina == "⚡ Eficiencia":
    st.title("⚡ Consultas eficientes")
    st.subheader("PostgreSQL · EXPLAIN ANALYZE")
    forzar = st.checkbox("Forzar uso de índices (con pocos datos PostgreSQL puede preferir un escaneo secuencial)")
    consultas = {
        "Artículos de un juego (idx_articulos_juego)": ("SELECT * FROM articulos WHERE juego_id = %s", (1,)),
        "Calificaciones de un artículo (idx_calificaciones_articulo)":
            ("SELECT * FROM calificaciones WHERE articulo_id = %s", (1,)),
        "Seguidores de un usuario (idx_seguidores_seguido)": ("SELECT * FROM seguidores WHERE seguido_id = %s", (2,)),
    }
    nombre = st.selectbox("Consulta", list(consultas))
    sql, params = consultas[nombre]
    st.code(sql, language="sql")
    plan, e = seguro(pg.explicar, ROL, sql, params, forzar)
    if e:
        st.error(e)
    else:
        st.code(plan, language="text")

    st.subheader("MongoDB · explain()")
    st.code('db.contenidos.find({ articulo_id: 1 }).explain("executionStats")', language="javascript")
    r, e = seguro(mongo.explicar_busqueda, ROL, 1)
    if e:
        st.error(e)
    else:
        st.json(r)


# ============================================================== USUARIOS ===
elif pagina == "👥 Usuarios":
    st.title("👥 Administración de usuarios")
    usuarios, e = seguro(pg.listar_usuarios, ROL)
    if e:
        st.error(e)
    else:
        tabla(usuarios)
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Crear usuario")
        with st.form("crear_usuario", clear_on_submit=True):
            nombre = st.text_input("Nombre")
            email = st.text_input("Correo")
            password = st.text_input("Contraseña", type="password")
            rol_n = st.selectbox("Rol", ["lector", "editor", "admin"])
            pais = st.text_input("País")
            if st.form_submit_button("Crear"):
                r, e = seguro(pg.crear_usuario, ROL, nombre, email, password, rol_n, pais)
                if e:
                    st.error(e)
                else:
                    aviso(f"Usuario {r['id']} creado (contraseña cifrada con bcrypt)")
    with c2:
        st.subheader("Modificar o eliminar")
        mapa = {u["id"]: f"{u['id']} · {u['nombre']} ({u['rol']})" for u in usuarios or []}
        uid = st.selectbox("Usuario", list(mapa), format_func=mapa.get)
        sel = next(u for u in usuarios if u["id"] == uid)
        nuevo_rol = st.selectbox("Rol", ["lector", "editor", "admin"],
                                 index=["lector", "editor", "admin"].index(sel["rol"]))
        activo = st.checkbox("Activo", sel["activo"])
        if st.button("Guardar"):
            _, e = seguro(pg.actualizar_usuario, ROL, uid, nuevo_rol, activo)
            if e:
                st.error(e)
            else:
                aviso("Usuario actualizado")
        if uid != yo["id"] and st.checkbox("Confirmo eliminar este usuario y sus artículos"):
            if st.button("Eliminar usuario", type="primary"):
                r, e = seguro(servicios.eliminar_usuario, ROL, uid, yo["id"])
                if e:
                    st.error(e)
                else:
                    aviso(f"Usuario eliminado ({len(r)} artículos borrados en ambas bases)")
    st.subheader("Actividad reciente (bitácora en MongoDB, expira a los 90 días)")
    filas, e = seguro(mongo.ultima_actividad, ROL)
    if e:
        st.error(e)
    else:
        tabla([{**f, "detalle": str(f.get("detalle"))} for f in filas or []])


# ============================================================= RESPALDOS ===
elif pagina == "💾 Respaldos":
    st.title("💾 Respaldos")
    script = Path("respaldo/respaldo.py")
    carpeta = Path("respaldos")
    st.caption("Ejecuta pg_dump y mongodump contra las bases remotas y guarda un .tar.gz con fecha y hora.")
    if not script.exists():
        st.warning("Aún no existe respaldo/respaldo.py")
    elif st.button("Ejecutar respaldo ahora", type="primary"):
        with st.spinner("Respaldando PostgreSQL y MongoDB…"):
            r = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
        (st.success if r.returncode == 0 else st.error)("Respaldo terminado" if r.returncode == 0 else "Falló el respaldo")
        st.code(r.stdout + r.stderr)
    archivos = sorted(carpeta.glob("*.tar.gz"), reverse=True) if carpeta.exists() else []
    tabla([{"archivo": a.name, "tamaño_KB": round(a.stat().st_size / 1024, 1)} for a in archivos])
