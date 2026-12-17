
import os
import ssl
from pathlib import Path
from dotenv import load_dotenv



BASE_DIR = Path(__file__).resolve().parent.parent

# Carregar primeiro as variáveis do ambiente principal.
load_dotenv(BASE_DIR / ".env", override=True)

DB_TARGET = os.getenv(
    "DJANGO_DB_TARGET",
    "local",
).strip().lower()

if DB_TARGET not in ("local", "tidb"):
    raise ValueError(
        "DJANGO_DB_TARGET deve ser local ou tidb."
    )

# Carregar configurações adicionais do TiDB.
if DB_TARGET == "tidb":
    ficheiro_tidb = BASE_DIR / ".env.tidb"

    if not ficheiro_tidb.exists():
        raise FileNotFoundError(
            "Ficheiro .env.tidb não encontrado."
        )

    load_dotenv(ficheiro_tidb, override=True)


def env_bool(nome, valor_padrao=False):
    return os.getenv(
        nome,
        str(valor_padrao),
    ).strip().lower() in (
        "true",
        "1",
        "yes",
        "on",
    )


# ======================================================
# SEGREDOS E MODO DE EXECUÇÃO
# ======================================================

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY")

if not SECRET_KEY:
    raise ValueError(
        "DJANGO_SECRET_KEY não foi definida no ficheiro .env."
    )

DEBUG = env_bool("DJANGO_DEBUG", True)


ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv(
        "DJANGO_ALLOWED_HOSTS",
        "127.0.0.1,localhost",
    ).split(",")
    if host.strip()
]


CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "DJANGO_CSRF_TRUSTED_ORIGINS",
        "",
    ).split(",")
    if origin.strip()
]


# ======================================================
# CLOUDINARY - ARMAZENAMENTO DE IMAGENS
# ======================================================

CLOUDINARY_CLOUD_NAME = os.getenv(
    "CLOUDINARY_CLOUD_NAME",
    "",
).strip()

CLOUDINARY_API_KEY = os.getenv(
    "CLOUDINARY_API_KEY",
    "",
).strip()

CLOUDINARY_API_SECRET = os.getenv(
    "CLOUDINARY_API_SECRET",
    "",
).strip()


CLOUDINARY_CONFIGURED = all([
    CLOUDINARY_CLOUD_NAME,
    CLOUDINARY_API_KEY,
    CLOUDINARY_API_SECRET,
])


# Só configurar Cloudinary quando as credenciais existem.
if CLOUDINARY_CONFIGURED:
    CLOUDINARY_STORAGE = {
        "CLOUD_NAME": CLOUDINARY_CLOUD_NAME,
        "API_KEY": CLOUDINARY_API_KEY,
        "API_SECRET": CLOUDINARY_API_SECRET,
        "SECURE": True,
    }


# ======================================================
# APLICAÇÕES
# ======================================================

DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]


THIRD_PARTY_APPS = [
    "django_filters",
    "crispy_forms",
    "crispy_bootstrap5",
]


LOCAL_APPS = [
    "core",
    "usuarios",
    "catalogo",
    "circulacao",
    "notificacoes",
    "catalogo.aquisicoes.apps.AquisicoesConfig",
    "circulacao.reservas.apps.ReservasConfig",
    "circulacao.multas.apps.MultasConfig",
    "core.relatorios.apps.RelatoriosConfig",
]


INSTALLED_APPS = (
    DJANGO_APPS
    + THIRD_PARTY_APPS
    + LOCAL_APPS
    + [
        "cloudinary_storage",
        "cloudinary",
    ]
)


# ======================================================
# MIDDLEWARE
# ======================================================

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "core.middleware.AutenticacaoPortalMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]


# ======================================================
# URLS E SERVIDORES
# ======================================================

ROOT_URLCONF = "config.urls"

WSGI_APPLICATION = "config.wsgi.application"

ASGI_APPLICATION = "config.asgi.application"


# ======================================================
# TEMPLATES
# ======================================================

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [
            BASE_DIR / "templates",
            BASE_DIR / "circulacao" / "emprestimos" / "templates",
            BASE_DIR / "circulacao" / "solicitacoes" / "templates",
            BASE_DIR / "circulacao" / "leituras" / "templates",
        ],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "notificacoes.context_processors.notificacoes_nao_lidas",
            ],
        },
    },
]


# ======================================================
# BASE DE DADOS - MYSQL / TIDB CLOUD
# ======================================================

DB_SSL_ENABLED = env_bool("DB_SSL_ENABLED", False)

DB_OPTIONS = {
    "charset": "utf8mb4",
    "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
}


if DB_SSL_ENABLED:
    DB_SSL_CA = Path(
        os.getenv(
            "DB_SSL_CA",
            str(BASE_DIR / "certs" / "tidb-ca.pem"),
        )
    )

    if not DB_SSL_CA.is_absolute():
        DB_SSL_CA = BASE_DIR / DB_SSL_CA

    if not DB_SSL_CA.is_file():
        raise FileNotFoundError(
            f"Certificado CA não encontrado: {DB_SSL_CA}"
        )

    DB_SSL_CONTEXT = ssl.create_default_context(
        cafile=str(DB_SSL_CA)
    )

    DB_OPTIONS["ssl"] = DB_SSL_CONTEXT


DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": os.getenv(
            "DB_NAME",
            "biblioteca_ispm",
        ),
        "USER": os.getenv(
            "DB_USER",
            "root",
        ),
        "PASSWORD": os.getenv(
            "DB_PASSWORD",
            "",
        ),
        "HOST": os.getenv(
            "DB_HOST",
            "127.0.0.1",
        ),
        "PORT": os.getenv(
            "DB_PORT",
            "3307",
        ),
        "OPTIONS": DB_OPTIONS,
        "CONN_MAX_AGE": 0 if DB_SSL_ENABLED else 60,
        "CONN_HEALTH_CHECKS": not DB_SSL_ENABLED,
    }
}


# ======================================================
# AUTENTICAÇÃO
# ======================================================

AUTH_USER_MODEL = "usuarios.Utilizador"

LOGIN_URL = "login"

LOGIN_REDIRECT_URL = "pagina_inicial"

LOGOUT_REDIRECT_URL = "pagina_inicial"


# ======================================================
# VALIDAÇÃO DE PALAVRAS-PASSE
# ======================================================

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "UserAttributeSimilarityValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "MinimumLengthValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "CommonPasswordValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "NumericPasswordValidator"
        ),
    },
]


# ======================================================
# INTERNACIONALIZAÇÃO
# ======================================================

LANGUAGE_CODE = "pt-pt"

TIME_ZONE = "Africa/Luanda"

USE_I18N = True

USE_TZ = True


# ======================================================
# FICHEIROS ESTÁTICOS
# ======================================================

STATIC_URL = "/static/"

STATICFILES_DIRS = [
    BASE_DIR / "static",
]

STATIC_ROOT = BASE_DIR / "staticfiles"


# ======================================================
# FICHEIROS MULTIMÉDIA
# ======================================================

MEDIA_URL = "/media/"

MEDIA_ROOT = BASE_DIR / "media"


# ======================================================
# ARMAZENAMENTO DE FICHEIROS
# ======================================================

if DEBUG:
    # DESENVOLVIMENTO LOCAL:
    # As imagens são guardadas no computador, em media/.
    DEFAULT_FILE_STORAGE = (
        "django.core.files.storage.FileSystemStorage"
    )

    STORAGES = {
        "default": {
            "BACKEND": (
                "django.core.files.storage.FileSystemStorage"
            ),
        },
        "staticfiles": {
            "BACKEND": (
                "django.contrib.staticfiles.storage.StaticFilesStorage"
            ),
        },
    }

else:
    # PRODUÇÃO:
    # Exigir Cloudinary configurado para evitar armazenamento
    # acidental de imagens no disco efémero do servidor.
    if not CLOUDINARY_CONFIGURED:
        raise ValueError(
            "Em produção, configura CLOUDINARY_CLOUD_NAME, "
            "CLOUDINARY_API_KEY e CLOUDINARY_API_SECRET."
        )

    DEFAULT_FILE_STORAGE = (
        "cloudinary_storage.storage.MediaCloudinaryStorage"
    )

    STORAGES = {
        "default": {
            "BACKEND": (
                "cloudinary_storage.storage.MediaCloudinaryStorage"
            ),
        },
        "staticfiles": {
            "BACKEND": (
                "django.contrib.staticfiles.storage.StaticFilesStorage"
            ),
        },
    }


# ======================================================
# CRISPY FORMS
# ======================================================

CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap5"

CRISPY_TEMPLATE_PACK = "bootstrap5"


# ======================================================
# SESSÕES
# ======================================================

SESSION_COOKIE_AGE = 60 * 60 * 8

SESSION_SAVE_EVERY_REQUEST = False

SESSION_EXPIRE_AT_BROWSER_CLOSE = False


# ======================================================
# SEGURANÇA
# ======================================================

X_FRAME_OPTIONS = "DENY"

SECURE_CONTENT_TYPE_NOSNIFF = True


if not DEBUG:
    SECURE_PROXY_SSL_HEADER = (
        "HTTP_X_FORWARDED_PROTO",
        "https",
    )

    SECURE_SSL_REDIRECT = env_bool(
        "DJANGO_SECURE_SSL_REDIRECT",
        True,
    )

    SESSION_COOKIE_SECURE = True

    CSRF_COOKIE_SECURE = True

    SECURE_HSTS_SECONDS = int(
        os.getenv(
            "DJANGO_SECURE_HSTS_SECONDS",
            "31536000",
        )
    )

    SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool(
        "DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS",
        False,
    )

    SECURE_HSTS_PRELOAD = False


# ======================================================
# E-MAIL
# ======================================================

EMAIL_BACKEND = os.getenv(
    "EMAIL_BACKEND",
    "django.core.mail.backends.smtp.EmailBackend",
)

EMAIL_HOST = os.getenv(
    "EMAIL_HOST",
    "smtp.gmail.com",
)

EMAIL_PORT = int(
    os.getenv("EMAIL_PORT", "587")
)

EMAIL_USE_TLS = env_bool(
    "EMAIL_USE_TLS",
    True,
)

EMAIL_USE_SSL = env_bool(
    "EMAIL_USE_SSL",
    False,
)

EMAIL_HOST_USER = os.getenv(
    "EMAIL_HOST_USER",
    "",
)

EMAIL_HOST_PASSWORD = os.getenv(
    "EMAIL_HOST_PASSWORD",
    "",
)

DEFAULT_FROM_EMAIL = os.getenv(
    "DEFAULT_FROM_EMAIL",
    EMAIL_HOST_USER,
)

SERVER_EMAIL = DEFAULT_FROM_EMAIL

EMAIL_TIMEOUT = 20


if EMAIL_USE_TLS and EMAIL_USE_SSL:
    raise ValueError(
        "EMAIL_USE_TLS e EMAIL_USE_SSL não podem "
        "estar activos simultaneamente."
    )


# ======================================================
# GOOGLE BOOKS
# ======================================================

GOOGLE_BOOKS_API_KEY = os.getenv(
    "GOOGLE_BOOKS_API_KEY",
    "",
).strip()


# ======================================================
# PAGAMENTOS DE MULTAS
# ======================================================

BIBLIOTECA_PAGAMENTOS_BANCO = os.getenv(
    "BIBLIOTECA_PAGAMENTOS_BANCO",
    "",
)

BIBLIOTECA_PAGAMENTOS_TITULAR = os.getenv(
    "BIBLIOTECA_PAGAMENTOS_TITULAR",
    "",
)

BIBLIOTECA_PAGAMENTOS_IBAN = os.getenv(
    "BIBLIOTECA_PAGAMENTOS_IBAN",
    "",
)

BIBLIOTECA_PAGAMENTOS_INSTRUCOES = os.getenv(
    "BIBLIOTECA_PAGAMENTOS_INSTRUCOES",
    "Indique o número da multa na descrição da transferência.",
)

BIBLIOTECA_PAGAMENTOS_VALOR_MAX_MB = 5




DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
