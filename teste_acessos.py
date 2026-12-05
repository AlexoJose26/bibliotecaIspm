from django.test import Client
from usuarios.models import Utilizador

cliente = Client()

for utilizador in Utilizador.objects.filter(
    pk__in=[1, 2, 3, 4]
).select_related("perfil").order_by("id_utilizador"):

    cliente.force_login(utilizador)

    print("\n================================")
    print("Utilizador:", utilizador.nome_utilizador)
    print("Perfil:", utilizador.perfil.nome)
    print("ID do perfil:", utilizador.perfil_id)

    for pagina in ["/", "/dashboard/"]:
        resposta = cliente.get(
            pagina,
            HTTP_HOST="127.0.0.1"
        )

        print(
            "Página:", pagina,
            "| Estado:", resposta.status_code,
            "| Destino:", getattr(resposta, "url", "-")
        )
