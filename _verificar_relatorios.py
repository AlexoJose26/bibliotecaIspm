from django.template.loader import get_template

nomes = [
    "relatorios/dashboard.html",
    "relatorios/catalogo.html",
    "relatorios/emprestimos.html",
    "relatorios/reservas.html",
    "relatorios/leituras.html",
    "relatorios/multas.html",
    "relatorios/aquisicoes.html",
    "relatorios/solicitacoes.html",
    "relatorios/utilizadores.html",
]

erros = []

for nome in nomes:
    try:
        get_template(nome)
        print(f"[OK] {nome}")
    except Exception as erro:
        erros.append(nome)
        print(f"[ERRO] {nome}: {erro}")

print("\n========== RESULTADO ==========")
print(f"Templates verificados: {len(nomes)}")
print(f"Templates com erro: {len(erros)}")

if erros:
    print("Ficheiros que precisam de correcção:")
    for nome in erros:
        print(f" - {nome}")
else:
    print("TODOS OS RELATÓRIOS COMPILAM CORRECTAMENTE.")
