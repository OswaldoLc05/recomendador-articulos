-- =====================================================================
-- GameGraph · 03_seguridad.sql  ·  Usuarios, roles y privilegios (PostgreSQL)
-- Ejecutar con el usuario dueño de la base:  psql "$PG_URL" -f sql/03_seguridad.sql
--
-- Modelo de seguridad (principio de mínimo privilegio):
--   gg_lector  -> solo lectura
--   gg_editor  -> lectura + publicar/editar artículos, calificar, seguir
--   gg_admin   -> todo sobre las tablas de la app (incluye borrar y administrar usuarios)
-- Los roles de grupo NO pueden iniciar sesión; los usuarios de login heredan de ellos.
-- Cambia las contraseñas antes de usarlo en producción.
-- =====================================================================

SET client_min_messages TO error;

-- ---------------------------------------------- LIMPIEZA (re-ejecutable) ---
DO $$
DECLARE r TEXT;
BEGIN
    FOREACH r IN ARRAY ARRAY['app_admin','app_editor','app_lector','gg_admin','gg_editor','gg_lector'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
            EXECUTE format('REVOKE ALL ON ALL TABLES IN SCHEMA public FROM %I', r);
            EXECUTE format('REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM %I', r);
            EXECUTE format('REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM %I', r);
            EXECUTE format('REVOKE ALL ON SCHEMA public FROM %I', r);
            EXECUTE format('DROP ROLE %I', r);
        END IF;
    END LOOP;
END $$;

RESET client_min_messages;

-- ------------------------------------------------------ ROLES DE GRUPO ---
CREATE ROLE gg_lector NOLOGIN;
CREATE ROLE gg_editor NOLOGIN;
CREATE ROLE gg_admin  NOLOGIN;

-- Nadie (PUBLIC) puede crear objetos en el esquema
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO gg_lector, gg_editor, gg_admin;

-- Lector: solo SELECT (excepto la columna password_hash de usuarios)
GRANT SELECT ON juegos, articulos, calificaciones, seguidores, v_articulos_resumen TO gg_lector;
GRANT SELECT (id, nombre, email, rol, pais, activo, creado_en) ON usuarios TO gg_lector;

-- Editor: hereda lo del lector y además escribe contenido
GRANT gg_lector TO gg_editor;
GRANT INSERT, UPDATE ON articulos TO gg_editor;
GRANT INSERT, UPDATE, DELETE ON calificaciones, seguidores TO gg_editor;
GRANT EXECUTE ON FUNCTION calificar_articulo(INT, INT, INT) TO gg_editor;
GRANT EXECUTE ON FUNCTION actualizar_articulo(INT, TEXT, TEXT, INT) TO gg_editor;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO gg_editor;

-- Admin: control total de los datos de la app
GRANT gg_editor TO gg_admin;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO gg_admin;
GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO gg_admin;

-- Las funciones son ejecutables por PUBLIC por defecto: se restringe
REVOKE EXECUTE ON FUNCTION calificar_articulo(INT, INT, INT) FROM PUBLIC;
REVOKE EXECUTE ON FUNCTION actualizar_articulo(INT, TEXT, TEXT, INT) FROM PUBLIC;

-- ---------------------------------------------- USUARIOS DE CONEXIÓN ---
-- Contraseñas largas: Neon exige contraseñas robustas para roles creados por SQL
CREATE ROLE app_lector LOGIN PASSWORD 'Lector-GameGraph-2026-q7Rx!Vb' IN ROLE gg_lector CONNECTION LIMIT 10;
CREATE ROLE app_editor LOGIN PASSWORD 'Editor-GameGraph-2026-m3Tz!Kp' IN ROLE gg_editor CONNECTION LIMIT 10;
CREATE ROLE app_admin  LOGIN PASSWORD 'Admin-GameGraph-2026-w9Ld!Hs'  IN ROLE gg_admin  CONNECTION LIMIT 5;

-- -------------------------------------------------------- VERIFICACIÓN ---
SELECT r.rolname AS usuario, r.rolcanlogin AS puede_login,
       ARRAY(SELECT b.rolname FROM pg_auth_members m JOIN pg_roles b ON b.oid = m.roleid
             WHERE m.member = r.oid) AS hereda_de
FROM pg_roles r
WHERE r.rolname LIKE 'app_%' OR r.rolname LIKE 'gg_%'
ORDER BY 1;
