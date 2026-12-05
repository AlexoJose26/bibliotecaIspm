from django.db import transaction
from catalogo.models import Livro, Exemplar

inventario_teste = [
    ("9788535236996", "ALG", 3),
    ("9788577803828", "PROJ", 2),
    ("9788543025001", "BD", 3),
    ("9788576052371", "SO", 2),
]

localizacao = "Biblioteca ISPM - localização de teste"
observacao = (
    "DADO FICTICIO - EXEMPLAR DE TESTE. "
    "Substituir após consulta do inventário físico."
)

with transaction.atomic():
    total_criados = 0

    for isbn, prefixo, quantidade in inventario_teste:
        livro = Livro.objects.get(isbn=isbn)

        for numero in range(1, quantidade + 1):
            codigo = f"TESTE-{prefixo}-{numero:03d}"

            exemplar, criado = Exemplar.objects.get_or_create(
                codigo=codigo,
                defaults={
                    "livro": livro,
                    "localizacao": localizacao,
                    "estado": "disponivel",
                    "observacoes": observacao,
                }
            )

            if criado:
                total_criados += 1
                print(f"CRIADO: {codigo} | {livro.titulo}")
            else:
                print(f"JÁ EXISTE: {codigo} | {livro.titulo}")

print("\n===== RESULTADO DO INVENTÁRIO DE TESTE =====")
print("Novos exemplares:", total_criados)

for livro in Livro.objects.filter(isbn__in=[
    item[0] for item in inventario_teste
]).order_by("titulo"):
    total = Exemplar.objects.filter(livro=livro).count()
    print(f"{livro.titulo}: {total} exemplar(es)")

print("TOTAL DE EXEMPLARES:", Exemplar.objects.count())
