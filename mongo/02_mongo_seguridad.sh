#!/usr/bin/env bash
# =====================================================================
# GameGraph · 02_mongo_seguridad.sh · Usuarios, roles y privilegios (MongoDB Atlas)
#
# En MongoDB Atlas los usuarios y roles NO se crean con db.createUser/createRole:
# se administran a nivel de proyecto con la Atlas CLI (o en la interfaz web,
# Database & Network Access). Este script usa la Atlas CLI oficial.
#
# Requisitos:  atlas auth login   (una vez, inicia sesión en el navegador)
# Ejecutar:    bash mongo/02_mongo_seguridad.sh
#
# Modelo (mínimo privilegio, mismo esquema que PostgreSQL):
#   gg_lector_mongo  -> find en gamegraph + insert solo en comentarios y bitacora
#   gg_editor_mongo  -> find, insert, update en gamegraph (no puede borrar)
#   gg_admin_mongo   -> readWrite en gamegraph (incluye borrar)
# =====================================================================
set -euo pipefail

DB="gamegraph"

echo "== Roles personalizados"
atlas customDbRoles create gg_lector_mongo \
  --privilege "FIND@${DB},INSERT@${DB}.comentarios,INSERT@${DB}.bitacora"

atlas customDbRoles create gg_editor_mongo \
  --privilege "FIND@${DB},INSERT@${DB},UPDATE@${DB}"

atlas customDbRoles create gg_admin_mongo \
  --inheritedRole "readWrite@${DB}"

echo "== Usuarios de conexión"
atlas dbusers create --username app_lector_mongo \
  --password 'LectorMongo2026Gg7Rx' --role gg_lector_mongo

atlas dbusers create --username app_editor_mongo \
  --password 'EditorMongo2026Gg3Tz' --role gg_editor_mongo

atlas dbusers create --username app_admin_mongo \
  --password 'AdminMongo2026Gg9Ld' --role gg_admin_mongo

echo "== Verificación"
atlas customDbRoles list
atlas dbusers list
