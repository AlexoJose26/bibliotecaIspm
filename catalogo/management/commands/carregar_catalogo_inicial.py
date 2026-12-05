
from django.core.management.base import BaseCommand
from django.db import transaction

from catalogo.models import Categoria, Autor


CATEGORIAS = {
    "Ciências Exactas e Naturais": [
        "Matemática",
        "Matemática Aplicada",
        "Estatística",
        "Física",
        "Química",
        "Astronomia",
        "Geologia",
        "Geofísica",
        "Meteorologia",
        "Ciências Naturais",
        "Biologia",
        "Botânica",
        "Zoologia",
        "Genética",
        "Microbiologia",
        "Biotecnologia",
        "Bioquímica",
        "Ecologia",
        "Ciências Ambientais",
        "Paleontologia",
        "Oceanografia",
    ],
    "Ciências da Saúde": [
        "Medicina",
        "Enfermagem",
        "Farmácia",
        "Odontologia",
        "Medicina Dentária",
        "Saúde Pública",
        "Nutrição",
        "Fisioterapia",
        "Psicologia Clínica",
        "Anatomia",
        "Fisiologia",
        "Patologia",
        "Imunologia",
        "Parasitologia",
        "Epidemiologia",
        "Saúde Materno-Infantil",
        "Laboratório Clínico",
        "Radiologia",
        "Medicina Veterinária",
    ],
    "Engenharias e Tecnologias": [
        "Engenharia Civil",
        "Engenharia Mecânica",
        "Engenharia Eléctrica",
        "Engenharia Electrónica",
        "Engenharia Informática",
        "Engenharia de Software",
        "Engenharia Química",
        "Engenharia Industrial",
        "Engenharia Agronómica",
        "Engenharia Ambiental",
        "Engenharia de Telecomunicações",
        "Engenharia de Petróleos",
        "Arquitectura",
        "Urbanismo",
        "Construção Civil",
        "Desenho Técnico",
        "Robótica",
        "Automação Industrial",
        "Inteligência Artificial",
        "Ciência de Dados",
        "Sistemas de Informação",
        "Redes de Computadores",
        "Segurança Informática",
        "Bases de Dados",
        "Programação",
        "Computação em Nuvem",
    ],
    "Ciências Sociais e Humanas": [
        "Filosofia",
        "História",
        "Geografia",
        "Sociologia",
        "Antropologia",
        "Ciência Política",
        "Relações Internacionais",
        "Psicologia",
        "Serviço Social",
        "Demografia",
        "Arqueologia",
        "Estudos Africanos",
        "Estudos Culturais",
        "Direitos Humanos",
        "Desenvolvimento Comunitário",
    ],
    "Educação e Pedagogia": [
        "Educação",
        "Pedagogia",
        "Didáctica",
        "Psicopedagogia",
        "Administração Escolar",
        "Gestão Educacional",
        "Supervisão Pedagógica",
        "Educação Especial",
        "Educação Inclusiva",
        "Formação de Professores",
        "Tecnologias Educativas",
        "Avaliação Educacional",
        "Currículo e Desenvolvimento Curricular",
        "Educação de Adultos",
        "Educação Pré-Escolar",
        "Ensino Primário",
        "Ensino Secundário",
        "Ensino Superior",
    ],
    "Letras e Comunicação": [
        "Língua Portuguesa",
        "Linguística",
        "Literatura",
        "Literatura Africana",
        "Literatura Angolana",
        "Literatura Brasileira",
        "Literatura Portuguesa",
        "Línguas Estrangeiras",
        "Tradução",
        "Interpretação",
        "Comunicação Social",
        "Jornalismo",
        "Relações Públicas",
        "Publicidade",
        "Marketing",
        "Estudos da Comunicação",
    ],
    "Direito e Administração": [
        "Direito",
        "Direito Constitucional",
        "Direito Civil",
        "Direito Penal",
        "Direito Administrativo",
        "Direito Internacional",
        "Direito Comercial",
        "Administração Pública",
        "Administração de Empresas",
        "Gestão",
        "Gestão de Recursos Humanos",
        "Gestão Financeira",
        "Contabilidade",
        "Auditoria",
        "Finanças",
        "Economia",
        "Economia Agrária",
        "Empreendedorismo",
        "Comércio",
        "Fiscalidade",
    ],
    "Agricultura e Ambiente": [
        "Agronomia",
        "Agricultura",
        "Agropecuária",
        "Zootecnia",
        "Silvicultura",
        "Engenharia Florestal",
        "Extensão Rural",
        "Ciências do Solo",
        "Irrigação e Drenagem",
        "Fitotecnia",
        "Produção Animal",
        "Produção Vegetal",
        "Pescas",
        "Aquacultura",
        "Conservação da Natureza",
        "Gestão Ambiental",
        "Recursos Hídricos",
        "Alterações Climáticas",
    ],
    "Artes e Design": [
        "Artes Visuais",
        "Pintura",
        "Escultura",
        "Desenho",
        "Música",
        "Teatro",
        "Cinema",
        "Fotografia",
        "Dança",
        "Design Gráfico",
        "Design Industrial",
        "Design de Interiores",
        "História da Arte",
        "Património Cultural",
    ],
    "Informação e Documentação": [
        "Biblioteconomia",
        "Ciência da Informação",
        "Arquivologia",
        "Gestão Documental",
        "Documentação",
        "Museologia",
        "Literacia da Informação",
    ],
    "Turismo e Hotelaria": [
        "Turismo",
        "Hotelaria",
        "Gestão Hoteleira",
        "Gastronomia",
        "Restauração",
        "Animação Turística",
        "Património Turístico",
    ],
}


AUTORES = [
    "Aristóteles",
    "Platão",
    "Sócrates",
    "Santo Agostinho",
    "René Descartes",
    "Immanuel Kant",
    "John Locke",
    "Jean-Jacques Rousseau",
    "Karl Marx",
    "Friedrich Nietzsche",
    "Michel Foucault",
    "Paulo Freire",
    "Jean Piaget",
    "Lev Vygotsky",
    "Maria Montessori",
    "John Dewey",
    "Émile Durkheim",
    "Max Weber",
    "Auguste Comte",
    "Pierre Bourdieu",
    "Adam Smith",
    "John Maynard Keynes",
    "Milton Friedman",
    "Amartya Sen",
    "Peter Drucker",
    "Frederick Taylor",
    "Henry Fayol",
    "Albert Einstein",
    "Isaac Newton",
    "Galileu Galilei",
    "Marie Curie",
    "Charles Darwin",
    "Gregor Mendel",
    "Louis Pasteur",
    "Stephen Hawking",
    "Carl Sagan",
    "Richard Feynman",
    "Alan Turing",
    "Ada Lovelace",
    "Donald Knuth",
    "Edsger Dijkstra",
    "Tim Berners-Lee",
    "Dennis Ritchie",
    "Andrew S. Tanenbaum",
    "Abraham Silberschatz",
    "Herbert Schildt",
    "Thomas H. Cormen",
    "Robert C. Martin",
    "Roger S. Pressman",
    "Ian Sommerville",
    "James Gosling",
    "William Stallings",
    "Michael Porter",
    "Philip Kotler",
    "Stephen P. Robbins",
    "Chiavenato",
    "Antonio Carlos Gil",
    "César Coll",
    "António Nóvoa",
    "Manuel Castells",
    "Noam Chomsky",
    "Ferdinand de Saussure",
    "Mikhail Bakhtin",
    "Umberto Eco",
    "William Shakespeare",
    "Machado de Assis",
    "José Saramago",
    "Mia Couto",
    "Pepetela",
    "Agostinho Neto",
    "Luandino Vieira",
    "Ondjaki",
    "Chinua Achebe",
    "Ngũgĩ wa Thiong'o",
    "Frantz Fanon",
    "Amílcar Cabral",
    "W. E. B. Du Bois",
    "Nelson Mandela",
    "Jared Diamond",
    "Rachel Carson",
    "Wangari Maathai",
    "Norman Borlaug",
    "Mahatma Gandhi",
    "Martin Luther King Jr.",
    "Hannah Arendt",
    "Simone de Beauvoir",
    "Virginia Woolf",
    "Gabriel García Márquez",
    "Jorge Amado",
    "Fernando Pessoa",
    "Camões",
    "Agatha Christie",
    "George Orwell",
    "Fyodor Dostoevsky",
    "Leo Tolstoy",
    "Charles Dickens",
    "Jane Austen",
    "Franz Kafka",
]


class Command(BaseCommand):
    help = (
        "Insere categorias académicas e autores iniciais "
        "na base de dados da Biblioteca ISPM."
    )

    @transaction.atomic
    def handle(self, *args, **options):
        total_categorias = 0
        total_autores = 0

        self.stdout.write(
            self.style.NOTICE(
                "A iniciar o carregamento do catálogo..."
            )
        )

        for grupo, nomes in CATEGORIAS.items():
            for nome in nomes:
                categoria, criada = Categoria.objects.get_or_create(
                    nome=nome,
                    defaults={
                        "descricao": grupo,
                    },
                )

                if criada:
                    total_categorias += 1

        for nome in AUTORES:
            autor, criada = Autor.objects.get_or_create(
                nome=nome,
                defaults={
                    "biografia": "",
                },
            )

            if criada:
                total_autores += 1

        self.stdout.write("")
        self.stdout.write(
            self.style.SUCCESS(
                "Carregamento concluído com sucesso."
            )
        )

        self.stdout.write(
            f"Novas categorias: {total_categorias}"
        )

        self.stdout.write(
            f"Novos autores: {total_autores}"
        )

        self.stdout.write(
            f"Total de categorias existentes: "
            f"{Categoria.objects.count()}"
        )

        self.stdout.write(
            f"Total de autores existentes: "
            f"{Autor.objects.count()}"
        )
