-- =====================================================================
-- GameGraph · 04_autenticacion.sql · Login seguro y funciones controladas
-- Ejecutar DESPUÉS de 03_seguridad.sql:  psql "$PG_URL" -f sql/04_autenticacion.sql
--
-- Ningún rol de la aplicación puede leer password_hash. El login se valida con
-- una función SECURITY DEFINER que solo devuelve id, nombre y rol si la
-- contraseña es correcta (bcrypt con pgcrypto).
-- =====================================================================

BEGIN;

CREATE OR REPLACE FUNCTION verificar_login(p_email TEXT, p_password TEXT)
RETURNS TABLE (id INT, nombre VARCHAR, rol VARCHAR)
LANGUAGE sql
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT u.id, u.nombre, u.rol
    FROM usuarios u
    WHERE u.email = lower(p_email)
      AND u.activo
      AND u.password_hash = crypt(p_password, u.password_hash);
$$;

REVOKE ALL ON FUNCTION verificar_login(TEXT, TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION verificar_login(TEXT, TEXT) TO gg_lector;   -- editor y admin la heredan

-- Los lectores pueden calificar, pero SOLO a través de esta función:
-- no tienen INSERT/UPDATE directo sobre calificaciones ni articulos.
ALTER FUNCTION calificar_articulo(INT, INT, INT) SECURITY DEFINER SET search_path = public;
GRANT EXECUTE ON FUNCTION calificar_articulo(INT, INT, INT) TO gg_lector;

COMMIT;
