from functools import lru_cache

from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict
)


class Settings(BaseSettings):

    # Información de la aplicación
    APP_NAME: str = "SGH - API Pública"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"

    # Configuración de PostgreSQL
    POSTGRES_HOST: str = "postgres"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "sgh_admin"
    POSTGRES_PASSWORD: str = ""
    POSTGRES_DB: str = "sgh_cloud"

    # Direcciones de los microservicios
    PACIENTES_URL: str = "http://pacientes:8000"
    CAMAS_URL: str = "http://camas:8000"
    MEDICAMENTOS_URL: str = "http://medicamentos:8000"
    HOSPITALIZACIONES_URL: str = "http://hospitalizaciones:8000"
    TRIAGE_URL: str = "http://triage:8000"
    SIGNOS_VITALES_URL: str = "http://signos-vitales:8000"

    # Configuración de comunicación
    REQUEST_TIMEOUT: float = 10.0
    CONNECT_TIMEOUT: float = 5.0

    # Configuración de seguridad JWT
    JWT_ALGORITHM: str = "RS256"
    JWT_PRIVATE_KEY: str = ""
    JWT_PUBLIC_KEY: str = ""
    JWT_ISSUER: str = "sgh-cloud"
    JWT_AUDIENCE: str = "sgh-api"
    JWT_EXPIRATION_MINUTES: int = 60

    # Usuario administrador inicial
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD_HASH: str = ""

    # Configuración de seguridad de usuarios
    PASSWORD_MIN_LENGTH: int = 4
    PASSWORD_MAX_LENGTH: int = 128
    SECURITY_ANSWER_MIN_LENGTH: int = 4

    # Configuración CORS
    CORS_ORIGINS: str = (
        "http://localhost:4200,"
        "http://127.0.0.1:4200"
    )

    # Parámetros de conexión a PostgreSQL
    @property
    def database_config(self) -> dict:

        return {
            "host": self.POSTGRES_HOST,
            "port": self.POSTGRES_PORT,
            "user": self.POSTGRES_USER,
            "password": self.POSTGRES_PASSWORD,
            "dbname": self.POSTGRES_DB,
            "connect_timeout": 5
        }

    @property
    def allowed_origins(self) -> list[str]:

        return [
            origin.strip()
            for origin in self.CORS_ORIGINS.split(",")
            if origin.strip()
        ]

    @property
    def servicios(self) -> dict[str, str]:

        return {
            "pacientes": self.PACIENTES_URL.rstrip("/"),
            "camas": self.CAMAS_URL.rstrip("/"),
            "medicamentos": self.MEDICAMENTOS_URL.rstrip("/"),
            "hospitalizaciones": self.HOSPITALIZACIONES_URL.rstrip("/"),
            "triage": self.TRIAGE_URL.rstrip("/"),
            "signos-vitales": self.SIGNOS_VITALES_URL.rstrip("/")
        }

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )


@lru_cache
def get_settings() -> Settings:

    return Settings()


settings = get_settings()