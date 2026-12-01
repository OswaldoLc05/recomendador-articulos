"""
GameGraph · restaurar.py · Restaura un respaldo en PostgreSQL y MongoDB

Uso:
  python respaldo/restaurar.py respaldos/gamegraph_AAAAMMDD_HHMMSS.tar.gz

⚠️ Reemplaza los datos actuales de ambas bases por los del respaldo.
Antes de restaurar verifica la huella SHA-256 de cada archivo contra el manifiesto.
"""
import hashlib
import json
import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")


def sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def main(paquete: str):
    respuesta = input(f"Se reemplazarán los datos actuales con {paquete}. Escribe SI para continuar: ")
    if respuesta.strip().upper() != "SI":
        print("Cancelado.")
        return

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        with tarfile.open(paquete, "r:gz") as tar:
            tar.extractall(tmp, filter="data")

        manifiesto = json.loads((tmp / "manifiesto.json").read_text(encoding="utf-8"))
        for nombre, datos in manifiesto["archivos"].items():
            if sha256(tmp / nombre) != datos["sha256"]:
                raise RuntimeError(f"La huella de {nombre} no coincide: respaldo dañado.")
        print(f"✔ Integridad verificada (respaldo del {manifiesto['fecha']})")

        subprocess.run(["pg_restore", "--clean", "--if-exists", "--no-owner",
                        "--dbname", os.environ["PG_URL"], str(tmp / "postgres.dump")], check=True)
        print("✔ PostgreSQL restaurado")

        subprocess.run(["mongorestore", "--uri", os.environ["MONGO_URL"], "--drop", "--gzip",
                        f"--archive={tmp / 'mongo_gamegraph.archive.gz'}",
                        "--nsInclude", "gamegraph.*", "--quiet"], check=True)
        print("✔ MongoDB restaurado")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Uso: python respaldo/restaurar.py respaldos/gamegraph_AAAAMMDD_HHMMSS.tar.gz")
    main(sys.argv[1])
