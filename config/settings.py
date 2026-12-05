
import os
from pathlib import Path

from dotenv import load_dotenv


# ======================================================
# CAMINHOS DO PROJECTO
# ======================================================

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


# ======================================================
# SEGURANÇA
# ======================================================

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY")

if not SECRET_KEY:
    raise ValueError(
        "DJANGO_SECRET_KEY não foi definida no ficheiro .env."
    )

DEBUG = os.getenv("DJANGO_DEBUG", "True").lower() == "true"

ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv(
        "DJANGO_ALLOWED_HOSTS",
        "127.0.0.1,localhost"
    ).split(",")
    if host.strip()
]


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

LOCAL_APPS = [
    "core",
    "usuarios",
    "catalogo",
    "circulacao",
    "reservas",
    "multas",
    "aquisicoes",
    "notificacoes",
    "relatorios",
]

THIRD_PARTY_APPS = [
    "django_filters",
    "crispy_forms",
    "crispy_bootstrap5",
]

INSTALLED_APPS = (
    DJANGO_APPS
    + THIRD_PARTY_APPS
    + LOCAL_APPS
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

    # Protecção de acesso ao portal
    "core.middleware.AutenticacaoPortalMiddleware",

    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]


# ======================================================
# CONFIGURAÇÕES PRINCIPAIS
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
# CONFIGURAÇÃO DE E-MAIL — GMAIL SMTP
# ======================================================

EMAIL_BACKEND = os.getenv(
    "EMAIL_BACKEND",
    "django.core.mail.backends.smtp.EmailBackend"
)

EMAIL_HOST = os.getenv(
    "EMAIL_HOST",
    "smtp.gmail.com"
)

EMAIL_PORT = int(
    os.getenv("EMAIL_PORT", "587")
)

EMAIL_USE_TLS = (
    os.getenv("EMAIL_USE_TLS", "True").lower() == "true"
)

EMAIL_USE_SSL = (
    os.getenv("EMAIL_USE_SSL", "False").lower() == "true"
)

EMAIL_HOST_USER = os.getenv(
    "EMAIL_HOST_USER",
    ""
)

EMAIL_HOST_PASSWORD = os.getenv(
    "EMAIL_HOST_PASSWORD",
    ""
)

DEFAULT_FROM_EMAIL = os.getenv(
    "DEFAULT_FROM_EMAIL",
    EMAIL_HOST_USER
)

SERVER_EMAIL = DEFAULT_FROM_EMAIL

EMAIL_TIMEOUT = 20

# Evita configurações incompatíveis de ligação SMTP.
if EMAIL_USE_TLS and EMAIL_USE_SSL:
    raise ValueError(
        "EMAIL_USE_TLS e EMAIL_USE_SSL não podem estar activos simultaneamente."
    )


# ======================================================
# BASE DE DADOS - MYSQL 8.0
# ======================================================

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",

        "NAME": os.getenv(
            "DB_NAME",
            "biblioteca_ispm"
        ),

        "USER": os.getenv(
            "DB_USER",
            "root"
        ),

        "PASSWORD": os.getenv(
            "DB_PASSWORD",
            ""
        ),

        "HOST": os.getenv(
            "DB_HOST",
            "127.0.0.1"
        ),

        # MySQL Server 8.0.46
        # XAMPP MariaDB permanece na porta 3306.
        "PORT": os.getenv(
            "DB_PORT",
            "3307"
        ),

        "OPTIONS": {
            "charset": "utf8mb4",
            "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
        },

        "CONN_MAX_AGE": 60,

        "CONN_HEALTH_CHECKS": True,
    }
}


# ======================================================
# AUTENTICAÇÃO
# ======================================================

AUTH_USER_MODEL = "usuarios.Utilizador"

LOGIN_URL = "login"

LOGIN_REDIRECT_URL = "dashboard"

LOGOUT_REDIRECT_URL = "login"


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
# CRISPY FORMS
# ======================================================

CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap5"

CRISPY_TEMPLATE_PACK = "bootstrap5"


# ======================================================
# SESSÕES
# ======================================================

SESSION_COOKIE_AGE = 60 * 60 * 8

SESSION_SAVE_EVERY_REQUEST = True

SESSION_EXPIRE_AT_BROWSER_CLOSE = False


# ======================================================
# SEGURANÇA ADICIONAL
# ======================================================

X_FRAME_OPTIONS = "DENY"

SECURE_CONTENT_TYPE_NOSNIFF = True


DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

GOOGLE_BOOKS_API_KEY = os.getenv(
    "GOOGLE_BOOKS_API_KEY",
    "",
).strip()

# =========================================================
# PAGAMENTOS DE MULTAS - BIBLIOTECA ISPM
# =========================================================

BIBLIOTECA_PAGAMENTOS_BANCO = os.getenv(
    "BIBLIOTECA_PAGAMENTOS_BANCO",
    ""
)

BIBLIOTECA_PAGAMENTOS_TITULAR = os.getenv(
    "BIBLIOTECA_PAGAMENTOS_TITULAR",
    ""
)

BIBLIOTECA_PAGAMENTOS_IBAN = os.getenv(
    "BIBLIOTECA_PAGAMENTOS_IBAN",
    ""
)

BIBLIOTECA_PAGAMENTOS_INSTRUCOES = os.getenv(
    "BIBLIOTECA_PAGAMENTOS_INSTRUCOES",
    "Indique o número da multa na descrição da transferência."
)

BIBLIOTECA_PAGAMENTOS_VALOR_MAX_MB = 5
