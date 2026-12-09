from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt

from fastapi import Depends, HTTPException, status
from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)

from pwdlib import PasswordHash

from config import settings

from database import (
    obtener_usuario_por_nombre,
    obtener_usuario_por_id,
    registrar_ultimo_acceso
)


# ==================================================
# CONFIGURACIÓN DE SEGURIDAD
# ==================================================

password_hash = PasswordHash.recommended()

bearer_scheme = HTTPBearer(auto_error=False)


# Roles autorizados
ROLES_VALIDOS = {
    "Administrador",
    "Médico",
    "Enfermería",
    "Recepción"
}


# Preguntas de seguridad
PREGUNTAS_SEGURIDAD = [
    "¿Cuál es el nombre de tu primera mascota?",
    "¿En qué ciudad naciste?",
    "¿Cuál es el nombre de tu colegio?",
    "¿Cuál es tu comida favorita?",
    "¿Cuál es el nombre de tu mejor amigo de la infancia?",
    "¿Cuál es tu película favorita?"
]


# ==================================================
# PROTECCIÓN DE CONTRASEÑAS
# ==================================================

def generar_hash(contrasena: str) -> str:

    return password_hash.hash(contrasena)


def verificar_contrasena(
    contrasena: str,
    hash_almacenado: str
) -> bool:

    if not hash_almacenado:
        return False

    try:

        return password_hash.verify(
            contrasena,
            hash_almacenado
        )

    except Exception:

        return False


# ==================================================
# VALIDACIÓN DE CONTRASEÑAS
# ==================================================

def validar_contrasena(contrasena: str):

    if len(contrasena) < settings.PASSWORD_MIN_LENGTH:

        raise HTTPException(
            status_code=400,
            detail=(
                "La contraseña debe tener al menos "
                f"{settings.PASSWORD_MIN_LENGTH} caracteres"
            )
        )

    if len(contrasena) > settings.PASSWORD_MAX_LENGTH:

        raise HTTPException(
            status_code=400,
            detail=(
                "La contraseña no puede superar "
                f"{settings.PASSWORD_MAX_LENGTH} caracteres"
            )
        )

    if not contrasena.strip():

        raise HTTPException(
            status_code=400,
            detail="La contraseña no puede estar vacía"
        )


# ==================================================
# PREGUNTAS Y RESPUESTAS DE SEGURIDAD
# ==================================================

def normalizar_respuesta(respuesta: str) -> str:

    return " ".join(
        respuesta.strip().casefold().split()
    )


def validar_pregunta_seguridad(pregunta: str):

    if pregunta not in PREGUNTAS_SEGURIDAD:

        raise HTTPException(
            status_code=400,
            detail="Selecciona una pregunta de seguridad válida"
        )


def generar_hash_respuesta(respuesta: str) -> str:

    respuesta_normalizada = normalizar_respuesta(
        respuesta
    )

    if (
        len(respuesta_normalizada)
        < settings.SECURITY_ANSWER_MIN_LENGTH
    ):

        raise HTTPException(
            status_code=400,
            detail=(
                "La respuesta de seguridad debe tener "
                f"al menos {settings.SECURITY_ANSWER_MIN_LENGTH} "
                "caracteres"
            )
        )

    if len(respuesta_normalizada) > 250:

        raise HTTPException(
            status_code=400,
            detail="La respuesta de seguridad es demasiado larga"
        )

    return generar_hash(respuesta_normalizada)


def verificar_respuesta_seguridad(
    respuesta: str,
    hash_almacenado: str
) -> bool:

    return verificar_contrasena(
        normalizar_respuesta(respuesta),
        hash_almacenado
    )


# ==================================================
# CLAVES RSA
# ==================================================

def obtener_clave_privada() -> str:

    clave = settings.JWT_PRIVATE_KEY.replace(
        "\\n",
        "\n"
    ).strip()

    if not clave:

        raise HTTPException(
            status_code=503,
            detail="La clave privada JWT no está configurada"
        )

    return clave


def obtener_clave_publica() -> str:

    clave = settings.JWT_PUBLIC_KEY.replace(
        "\\n",
        "\n"
    ).strip()

    if not clave:

        raise HTTPException(
            status_code=503,
            detail="La clave pública JWT no está configurada"
        )

    return clave


# ==================================================
# ERROR DE AUTENTICACIÓN
# ==================================================

def error_autenticacion(mensaje: str):

    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=mensaje,
        headers={
            "WWW-Authenticate": "Bearer"
        }
    )


# ==================================================
# GENERAR TOKEN JWT
# ==================================================

def crear_token(
    usuario: str,
    rol: str
) -> str:

    registro = obtener_usuario_por_nombre(usuario)

    if not registro or not registro["activo"]:

        raise error_autenticacion(
            "La cuenta no está disponible"
        )

    if (
        rol not in ROLES_VALIDOS
        or registro["rol"] != rol
    ):

        raise error_autenticacion(
            "Rol de usuario no válido"
        )

    ahora = datetime.now(timezone.utc)

    expiracion = ahora + timedelta(
        minutes=settings.JWT_EXPIRATION_MINUTES
    )

    contenido = {
        "sub": registro["usuario"],
        "usuario_id": registro["id"],
        "rol": registro["rol"],
        "version_clave": registro["version_clave"],
        "iss": settings.JWT_ISSUER,
        "aud": settings.JWT_AUDIENCE,
        "iat": ahora,
        "nbf": ahora,
        "exp": expiracion,
        "jti": str(uuid4())
    }

    return jwt.encode(
        contenido,
        obtener_clave_privada(),
        algorithm="RS256"
    )


# ==================================================
# VALIDAR TOKEN JWT
# ==================================================

def validar_token(token: str) -> dict:

    try:

        contenido = jwt.decode(
            token,
            obtener_clave_publica(),
            algorithms=["RS256"],
            issuer=settings.JWT_ISSUER,
            audience=settings.JWT_AUDIENCE,
            options={
                "require": [
                    "sub",
                    "usuario_id",
                    "rol",
                    "version_clave",
                    "iss",
                    "aud",
                    "iat",
                    "nbf",
                    "exp",
                    "jti"
                ]
            }
        )

        if not isinstance(
            contenido.get("sub"),
            str
        ):

            raise error_autenticacion(
                "Usuario no válido"
            )

        if not contenido["sub"].strip():

            raise error_autenticacion(
                "Usuario no válido"
            )

        if (
            type(contenido.get("usuario_id")) is not int
            or contenido["usuario_id"] <= 0
        ):

            raise error_autenticacion(
                "Identificador de usuario no válido"
            )

        if (
            type(contenido.get("version_clave")) is not int
            or contenido["version_clave"] <= 0
        ):

            raise error_autenticacion(
                "Versión de sesión no válida"
            )

        if (
            not isinstance(contenido.get("rol"), str)
            or contenido["rol"] not in ROLES_VALIDOS
        ):

            raise error_autenticacion(
                "Rol de usuario no válido"
            )

        return contenido

    except jwt.ExpiredSignatureError:

        raise error_autenticacion(
            "El token ha expirado"
        )

    except jwt.InvalidTokenError:

        raise error_autenticacion(
            "Token inválido"
        )


# ==================================================
# INFORMACIÓN PÚBLICA DEL USUARIO
# ==================================================

def usuario_publico(usuario: dict) -> dict:

    return {
        "id": usuario["id"],
        "usuario": usuario["usuario"],
        "nombre_completo": usuario["nombre_completo"],
        "rol": usuario["rol"],
        "activo": usuario["activo"],
        "pregunta_seguridad": usuario["pregunta_seguridad"],
        "tiene_pregunta_seguridad": bool(
            usuario["pregunta_seguridad"]
            and usuario["respuesta_seguridad_hash"]
        ),
        "fecha_registro": usuario["fecha_registro"],
        "ultimo_acceso": usuario["ultimo_acceso"]
    }


# ==================================================
# OBTENER USUARIO AUTENTICADO
# ==================================================

def obtener_usuario_actual(
    credenciales: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    )
) -> dict:

    if credenciales is None:

        raise error_autenticacion(
            "Se requiere autenticación"
        )

    contenido = validar_token(
        credenciales.credentials
    )

    usuario = obtener_usuario_por_id(
        contenido["usuario_id"]
    )

    if not usuario:

        raise error_autenticacion(
            "La cuenta ya no existe"
        )

    if not usuario["activo"]:

        raise error_autenticacion(
            "La cuenta se encuentra desactivada"
        )

    if (
        usuario["version_clave"]
        != contenido["version_clave"]
    ):

        raise error_autenticacion(
            "La sesión ha sido invalidada. "
            "Inicia sesión nuevamente"
        )

    if usuario["rol"] != contenido["rol"]:

        raise error_autenticacion(
            "Los permisos de la cuenta han cambiado. "
            "Inicia sesión nuevamente"
        )

    if usuario["usuario"] != contenido["sub"]:

        raise error_autenticacion(
            "La información de la cuenta ha cambiado"
        )

    return usuario_publico(usuario)


# ==================================================
# CONTROL DE ACCESO POR ROLES
# ==================================================

def requerir_roles(*roles_permitidos: str):

    def verificar_rol(
        usuario: dict = Depends(
            obtener_usuario_actual
        )
    ):

        if usuario["rol"] not in roles_permitidos:

            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    "No tiene permisos para realizar "
                    "esta operación"
                )
            )

        return usuario

    return verificar_rol


# ==================================================
# AUTENTICAR USUARIOS
# ==================================================

def autenticar_usuario(
    usuario: str,
    contrasena: str
) -> dict:

    registro = obtener_usuario_por_nombre(
        usuario.strip()
    )

    if not registro:

        raise error_autenticacion(
            "Usuario o contraseña incorrectos"
        )

    if not verificar_contrasena(
        contrasena,
        registro["contrasena_hash"]
    ):

        raise error_autenticacion(
            "Usuario o contraseña incorrectos"
        )

    if not registro["activo"]:

        raise error_autenticacion(
            "La cuenta se encuentra desactivada"
        )

    registrar_ultimo_acceso(
        registro["id"]
    )

    registro_actualizado = obtener_usuario_por_id(
        registro["id"]
    )

    if (
        not registro_actualizado
        or not registro_actualizado["activo"]
        or registro_actualizado["version_clave"]
        != registro["version_clave"]
        or registro_actualizado["rol"] != registro["rol"]
    ):

        raise error_autenticacion(
            "La cuenta ha cambiado. "
            "Intenta iniciar sesión nuevamente"
        )

    return usuario_publico(
        registro_actualizado
    )


# ==================================================
# COMPATIBILIDAD CON LA API ANTERIOR
# ==================================================

def autenticar_administrador(
    usuario: str,
    contrasena: str
) -> dict:

    registro = autenticar_usuario(
        usuario,
        contrasena
    )

    if registro["rol"] != "Administrador":

        raise error_autenticacion(
            "Usuario o contraseña incorrectos"
        )

    return registro