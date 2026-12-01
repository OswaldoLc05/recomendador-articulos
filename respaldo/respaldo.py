"""
GameGraph · respaldo.py · Respaldo remoto de PostgreSQL (Neon) y MongoDB (Atlas)

Qué hace:
  1. pg_dump  -> copia completa de PostgreSQL en formato custom (comprimido).
  2. mongodump -> copia de la base gamegraph de MongoDB (archivo .gz con
                  documentos, índices y validadores).
  3. Genera un manifiesto (fecha, tamaños y huella SHA-256 de cada archivo).
  4. Empaqueta todo en respaldos/gamegraph_AAAAMMDD_HHMMSS.tar.gz
  5. Copia el paquete a una segunda ubicación (BACKUP_COPIA_DIR en .env),
     por ejemplo una carpeta sincronizada con la nube o una USB.
  6. Rotación: conserva solo los últimos RETENCION respaldos.

Uso manual:    python respaldo/respaldo.py
Uso automático (cron, todos los días a las 2:00):
  0 2 * * * cd /ruta/al/proyecto && venv/bin/python respaldo/respaldo.py >> respaldos/cron.log 2>&1
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")

CARPETA = RAIZ / "respaldos"
RETENCION = int(os.getenv("BACKUP_RETENCION", "7"))
COPIA = os.getenv("BACKUP_COPIA_DIR", "")


def log(mensaje: str):
    linea = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {mensaje}"
    print(linea, flush=True)
    with open(CARPETA / "respaldo.log", "a", encoding="utf-8") as f:
        f.write(linea + "\n")


def ejecutar(nombre: str, comando: list[str]):
    """Ejecuta una herramienta externa; si falla, detiene el respaldo."""
    if not shutil.which(comando[0]):
        raise RuntimeError(f"No se encontró {comando[0]}. Instálalo antes de respaldar.")
    inicio = datetime.now()
    r = subprocess.run(comando, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"{nombre} falló:\n{r.stderr.strip()}")
    log(f"{nombre} OK ({(datetime.now() - inicio).total_seconds():.1f} s)")


def sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def rotar():
    paquetes = sorted(CARPETA.glob("gamegraph_*.tar.gz"))
    for viejo in paquetes[:-RETENCION]:
        viejo.unlink()
        log(f"Rotación: eliminado {viejo.name}")


def main():
    CARPETA.mkdir(exist_ok=True)
    marca = datetime.now().strftime("%Y%m%d_%H%M%S")
    temporal = CARPETA / f"tmp_{marca}"
    temporal.mkdir()
    pg_url, mongo_url = os.getenv("PG_URL"), os.getenv("MONGO_URL")
    if not pg_url or not mongo_url:
        raise RuntimeError("Faltan PG_URL o MONGO_URL en el archivo .env")

    try:
        log("=== Inicio del respaldo ===")
        pg_archivo = temporal / "postgres.dump"
        ejecutar("pg_dump (PostgreSQL · Neon)",
                 ["pg_dump", "--format=custom", "--compress=6", "--no-owner",
                  "--file", str(pg_archivo), pg_url])

        mongo_archivo = temporal / "mongo_gamegraph.archive.gz"
        ejecutar("mongodump (MongoDB · Atlas)",
                 ["mongodump", "--uri", mongo_url, "--db", "gamegraph",
                  "--gzip", f"--archive={mongo_archivo}", "--quiet"])

        manifiesto = {
            "sistema": "GameGraph",
            "fecha": datetime.now().isoformat(timespec="seconds"),
            "archivos": {a.name: {"bytes": a.stat().st_size, "sha256": sha256(a)}
                         for a in (pg_archivo, mongo_archivo)},
        }
        (temporal / "manifiesto.json").write_text(json.dumps(manifiesto, indent=2), encoding="utf-8")

        paquete = CARPETA / f"gamegraph_{marca}.tar.gz"
        with tarfile.open(paquete, "w:gz") as tar:
            for archivo in temporal.iterdir():
                tar.add(archivo, arcname=archivo.name)
        log(f"Paquete creado: {paquete.name} ({paquete.stat().st_size / 1024:.1f} KB)")

        if COPIA:
            destino = Path(COPIA).expanduser()
            destino.mkdir(parents=True, exist_ok=True)
            shutil.copy2(paquete, destino / paquete.name)
            log(f"Copia secundaria en {destino}")

        rotar()
        log("=== Respaldo terminado correctamente ===")
    finally:
        shutil.rmtree(temporal, ignore_errors=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        CARPETA.mkdir(exist_ok=True)
        log(f"ERROR: {e}")
        sys.exit(1)
