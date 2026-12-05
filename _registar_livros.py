from django.db import transaction
from django.utils import timezone
from catalogo.models import Livro, Autor, Categoria, Editora, LivroAutor, LivroCurso
from usuarios.models import Curso

livros = [
    {
        "titulo": "Sistemas Operacionais Modernos",
        "isbn": "9788576052371",
        "ano": 2010,
        "edicao": "3.ª edição",
        "editora": "Pearson Prentice Hall",
        "categoria": "Informática",
        "autores": ["Andrew S. Tanenbaum"],
        "descricao": "Obra de referência sobre arquitectura, funcionamento e gestão de sistemas operacionais."
    },
    {
        "titulo": "Algoritmos: Teoria e Prática",
        "isbn": "9788535236996",
        "ano": 2012,
        "edicao": "3.ª edição",
        "editora": "GEN LTC",
        "categoria": "Informática",
        "autores": [
            "Thomas H. Cormen",
            "Charles E. Leiserson",
            "Ronald L. Rivest",
            "Clifford Stein"
        ],
        "descricao": "Aborda algoritmos, análise de complexidade e técnicas de resolução de problemas."
    },
    {
        "titulo": "Sistemas de Banco de Dados",
        "isbn": "9788543025001",
        "ano": 2019,
        "edicao": None,
        "editora": "Pearson Universidades",
        "categoria": "Bases de Dados",
        "autores": ["Ramez Elmasri", "Shamkant B. Navathe"],
        "descricao": "Aborda modelação, projecto, linguagens e implementação de sistemas de bases de dados."
    },
    {
        "titulo": "Projeto de Banco de Dados",
        "isbn": "9788577803828",
        "ano": 2009,
        "edicao": "6.ª edição",
        "editora": "Bookman",
        "categoria": "Bases de Dados",
        "autores": ["Carlos Alberto Heuser"],
        "descricao": "Obra sobre modelação e projecto de bases de dados."
    }
]

with transaction.atomic():
    curso = Curso.objects.get(pk=1)

    for dados in livros:
        categoria = Categoria.objects.get(nome=dados["categoria"])
        editora, _ = Editora.objects.get_or_create(nome=dados["editora"])

        livro, criado = Livro.objects.get_or_create(
            isbn=dados["isbn"],
            defaults={
                "titulo": dados["titulo"],
                "editora": editora,
                "categoria": categoria,
                "ano_publicacao": dados["ano"],
                "edicao": dados["edicao"],
                "descricao": dados["descricao"],
                "data_registo": timezone.now(),
            }
        )

        for nome in dados["autores"]:
            autor, _ = Autor.objects.get_or_create(nome=nome)
            LivroAutor.objects.get_or_create(
                livro=livro,
                autor=autor
            )

        LivroCurso.objects.get_or_create(
            livro=livro,
            curso=curso,
            defaults={"tipo": "complementar"}
        )

        estado = "CRIADO" if criado else "JÁ EXISTIA"
        print(f"{estado}: {livro.titulo} | ISBN: {livro.isbn}")

print("\n===== RESULTADO =====")
print("Livros:", Livro.objects.count())
print("Autores:", Autor.objects.count())
print("Editoras:", Editora.objects.count())
print("Relações livro-autor:", LivroAutor.objects.count())
print("Relações livro-curso:", LivroCurso.objects.count())
