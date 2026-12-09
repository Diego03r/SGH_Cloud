import psycopg

from contextlib import contextmanager
from psycopg.rows import dict_row

from config import settings


# ==================================================
# CONEXIÓN A POSTGRESQL
# ==================================================

@contextmanager
def obtener_conexion():

    with psycopg.connect(
        **settings.database_config,
        row_factory=dict_row
    ) as conexion:

        yield conexion


# ==================================================
# INICIALIZACIÓN DE LA BASE DE DATOS
# ==================================================

def inicializar_base_datos():

    with obtener_conexion() as conexion:

        with conexion.cursor() as cursor:

            # Tabla de usuarios
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS usuarios (
                    id BIGINT GENERATED ALWAYS AS IDENTITY
                        PRIMARY KEY,

                    usuario VARCHAR(100) NOT NULL UNIQUE,

                    nombre_completo VARCHAR(150) NOT NULL,

                    contrasena_hash TEXT NOT NULL,

                    rol VARCHAR(30) NOT NULL
                        DEFAULT 'Recepción',

                    activo BOOLEAN NOT NULL DEFAULT TRUE,

                    pregunta_seguridad VARCHAR(250),

                    respuesta_seguridad_hash TEXT,

                    version_clave INTEGER NOT NULL DEFAULT 1,

                    fecha_registro TIMESTAMPTZ NOT NULL
                        DEFAULT CURRENT_TIMESTAMP,

                    fecha_actualizacion TIMESTAMPTZ NOT NULL
                        DEFAULT CURRENT_TIMESTAMP,

                    ultimo_acceso TIMESTAMPTZ,

                    CONSTRAINT usuarios_rol_valido
                        CHECK (
                            rol IN (
                                'Administrador',
                                'Médico',
                                'Enfermería',
                                'Recepción'
                            )
                        )
                )
            """)

            # Evitar usuarios duplicados por mayúsculas
            cursor.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS
                    idx_usuarios_nombre_unico
                ON usuarios (LOWER(usuario))
            """)

            # Índice para consultar usuarios activos
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS
                    idx_usuarios_activos
                ON usuarios (activo)
            """)

            # Índice para consultar usuarios por rol
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS
                    idx_usuarios_roles
                ON usuarios (rol)
            """)

            # Tabla de notificaciones
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS notificaciones (
                    id BIGINT GENERATED ALWAYS AS IDENTITY
                        PRIMARY KEY,

                    usuario_id BIGINT
                        REFERENCES usuarios(id)
                        ON DELETE SET NULL,

                    titulo VARCHAR(150) NOT NULL,

                    mensaje TEXT NOT NULL,

                    tipo VARCHAR(50) NOT NULL
                        DEFAULT 'informacion',

                    leida BOOLEAN NOT NULL DEFAULT FALSE,

                    fecha_creacion TIMESTAMPTZ NOT NULL
                        DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Índice para consultar notificaciones
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS
                    idx_notificaciones_leidas
                ON notificaciones (leida, fecha_creacion)
            """)

            # Crear administrador inicial
            if not settings.ADMIN_PASSWORD_HASH:

                raise RuntimeError(
                    "El administrador inicial no está configurado"
                )

            cursor.execute("""
                INSERT INTO usuarios (
                    usuario,
                    nombre_completo,
                    contrasena_hash,
                    rol,
                    activo
                )
                VALUES (%s, %s, %s, %s, TRUE)

                ON CONFLICT DO NOTHING
            """, (
                settings.ADMIN_USERNAME,
                "Administrador del sistema",
                settings.ADMIN_PASSWORD_HASH,
                "Administrador"
            ))


# ==================================================
# VERIFICAR CONEXIÓN
# ==================================================

def verificar_conexion() -> bool:

    try:

        with obtener_conexion() as conexion:

            with conexion.cursor() as cursor:

                cursor.execute("SELECT 1 AS estado")

                resultado = cursor.fetchone()

                return (
                    resultado is not None
                    and resultado["estado"] == 1
                )

    except psycopg.Error:

        return False


# ==================================================
# CONSULTAR USUARIO POR NOMBRE
# ==================================================

def obtener_usuario_por_nombre(usuario: str):

    with obtener_conexion() as conexion:

        with conexion.cursor() as cursor:

            cursor.execute("""
                SELECT *
                FROM usuarios
                WHERE LOWER(usuario) = LOWER(%s)
            """, (
                usuario.strip(),
            ))

            return cursor.fetchone()


# ==================================================
# CONSULTAR USUARIO POR ID
# ==================================================

def obtener_usuario_por_id(usuario_id: int):

    with obtener_conexion() as conexion:

        with conexion.cursor() as cursor:

            cursor.execute("""
                SELECT *
                FROM usuarios
                WHERE id = %s
            """, (
                usuario_id,
            ))

            return cursor.fetchone()


# ==================================================
# REGISTRAR ÚLTIMO ACCESO
# ==================================================

def registrar_ultimo_acceso(usuario_id: int):

    with obtener_conexion() as conexion:

        with conexion.cursor() as cursor:

            cursor.execute("""
                UPDATE usuarios

                SET ultimo_acceso = CURRENT_TIMESTAMP

                WHERE id = %s
            """, (
                usuario_id,
            ))


# ==================================================
# CREAR NOTIFICACIÓN
# ==================================================

def crear_notificacion(
    titulo: str,
    mensaje: str,
    tipo: str = "informacion",
    usuario_id: int | None = None
):

    with obtener_conexion() as conexion:

        with conexion.cursor() as cursor:

            cursor.execute("""
                INSERT INTO notificaciones (
                    usuario_id,
                    titulo,
                    mensaje,
                    tipo
                )

                VALUES (%s, %s, %s, %s)

                RETURNING id
            """, (
                usuario_id,
                titulo,
                mensaje,
                tipo
            ))

            resultado = cursor.fetchone()

            return resultado["id"]