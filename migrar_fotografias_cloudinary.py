import os
import django
from pathlib import Path
from urllib.request import Request, urlopen
from django.conf import settings
from django.core.files import File
from django.core.files.storage import default_storage

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from usuarios.models import Utilizador

if not settings.CLOUDINARY_CONFIGURED:
    raise SystemExit("ERRO: Cloudinary não está configurado.")

media_root = Path(settings.MEDIA_ROOT).resolve()

fotografias = list(
    Utilizador.objects
    .exclude(foto__isnull=True)
    .exclude(foto="")
    .values_list("id_utilizador", "foto")
)

print("\n========== TRANSFERÊNCIA PARA CLOUDINARY ==========")
print(f"Fotografias encontradas: {len(fotografias)}\n")

sucesso = 0
falhas = 0

for utilizador_id, caminho in fotografias:
    caminho = caminho.replace("\\", "/")
    ficheiro_local = (media_root / caminho).resolve()

    print(f"Utilizador ID: {utilizador_id}")
    print(f"Caminho na BD: {caminho}")

    try:
        if not ficheiro_local.is_relative_to(media_root):
            raise ValueError("Caminho fora da pasta media.")

        if not ficheiro_local.is_file():
            raise FileNotFoundError(f"Ficheiro local não encontrado: {ficheiro_local}")

        if default_storage.exists(caminho):
            print("Cloudinary: ficheiro já existe; transferência ignorada.")
        else:
            with ficheiro_local.open("rb") as ficheiro:
                nome_guardado = default_storage.save(
                    caminho,
                    File(ficheiro)
                )

            print("Transferência: concluída.")
            print(f"Nome devolvido pelo armazenamento: {nome_guardado}")

        url = default_storage.url(caminho)
        pedido = Request(url, method="GET")

        with urlopen(pedido, timeout=30) as resposta:
            tipo = resposta.headers.get("Content-Type", "")
            if resposta.status != 200 or not tipo.startswith("image/"):
                raise RuntimeError(
                    f"Resposta inesperada: HTTP {resposta.status}, {tipo}"
                )

        print("Verificação online: OK")
        print(f"URL: {url}")
        sucesso += 1

    except Exception as erro:
        print(f"ERRO: {erro}")
        falhas += 1

    print("-" * 60)

print("\n========== RESULTADO ==========")
print(f"Transferências/verificações bem-sucedidas: {sucesso}")
print(f"Falhas: {falhas}")
print("A base de dados não foi alterada.")
print("Os ficheiros locais foram preservados.")
