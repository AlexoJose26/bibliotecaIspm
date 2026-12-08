import os
import django
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.conf import settings
from usuarios.models import Utilizador

media = Path(settings.MEDIA_ROOT)

print("\n========== FOTOGRAFIAS NA BASE DE DADOS ==========")

registos = list(
    Utilizador.objects
    .exclude(foto__isnull=True)
    .exclude(foto="")
    .values_list("id_utilizador", "foto")
)

print("Total de utilizadores com fotografia:", len(registos))

for identificador, foto in registos:
    caminho = media / foto.lstrip("/\\")
    print(
        f"ID: {identificador} | "
        f"Caminho: {foto} | "
        f"Ficheiro local: {'EXISTE' if caminho.is_file() else 'NÃO ENCONTRADO'}"
    )

print("\n========== FICHEIROS NA PASTA MEDIA ==========")

if media.exists():
    ficheiros = [
        ficheiro for ficheiro in media.rglob("*")
        if ficheiro.is_file()
    ]

    print("Total de ficheiros:", len(ficheiros))

    for ficheiro in ficheiros:
        print(
            f"{ficheiro.relative_to(media)} | "
            f"{ficheiro.stat().st_size} bytes"
        )
else:
    print("A pasta media não existe.")
