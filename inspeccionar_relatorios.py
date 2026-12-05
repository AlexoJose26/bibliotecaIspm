from django.db import connection

objetos = [
    "emprestimo",
    "leitura_presencial",
    "multa",
    "reserva",
    "livro",
    "exemplar",
    "livro_curso",
    "curso",
    "utilizador",
    "perfil",
    "vw_emprestimos_atrasados",
    "vw_historico_leitor",
    "vw_catalogo",
    "vw_bibliografia_por_curso",
    "vw_livros_em_falta",
]

with connection.cursor() as cursor:
    for nome in objetos:
        print("\n" + "=" * 70)
        print("ESTRUTURA:", nome)
        print("=" * 70)

        if nome.startswith("vw_"):
            cursor.execute(f"SHOW CREATE VIEW `{nome}`")
        else:
            cursor.execute(f"SHOW CREATE TABLE `{nome}`")

        resultado = cursor.fetchone()
        print(resultado[1])
