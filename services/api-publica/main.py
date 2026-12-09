import asyncio
import json
import logging
import time

from contextlib import asynccontextmanager
from uuid import uuid4
from datetime import datetime, timezone
from urllib.parse import quote

import httpx

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    Request
)

from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from config import settings

from security import (
    crear_token,
    obtener_usuario_actual,
    autenticar_administrador,
    requerir_roles
)


# Configuración de logs
logging.basicConfig(
    level=logging.INFO,
    format="%(message)s"
)

logger = logging.getLogger("sgh-api")


# Roles del sistema
ADMIN = "Administrador"
MEDICO = "Médico"
ENFERMERIA = "Enfermería"
RECEPCION = "Recepción"


# Modelo de inicio de sesión
class LoginRequest(BaseModel):

    usuario: str = Field(
        min_length=1,
        max_length=100
    )

    contrasena: str = Field(
        min_length=1,
        max_length=256
    )


# Cliente HTTP compartido
@asynccontextmanager
async def lifespan(app: FastAPI):

    await asyncio.to_thread(inicializar_base_datos)

    app.state.cliente_http = httpx.AsyncClient(
        timeout=httpx.Timeout(
            settings.REQUEST_TIMEOUT,
            connect=settings.CONNECT_TIMEOUT
        ),
        follow_redirects=False
    )

    yield

    await app.state.cliente_http.aclose()


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "API pública centralizada del Sistema "
        "de Gestión de Hospitalización Cloud"
    ),
    version=settings.APP_VERSION,
    lifespan=lifespan
)


# Configuración CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=False,
    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "OPTIONS"
    ],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "X-Trace-ID"
    ],
    expose_headers=[
        "X-Trace-ID"
    ]
)


# Seguimiento de solicitudes
@app.middleware("http")
async def seguimiento_solicitudes(
    request: Request,
    call_next
):

    trace_id = str(uuid4())

    request.state.trace_id = trace_id

    inicio = time.perf_counter()

    try:

        respuesta = await call_next(request)

    except Exception:

        respuesta = JSONResponse(
            status_code=500,
            content={
                "detail": "Error interno del servidor",
                "trace_id": trace_id
            }
        )

    duracion = round(
        (time.perf_counter() - inicio) * 1000,
        2
    )

    respuesta.headers["X-Trace-ID"] = trace_id

    logger.info(
        json.dumps(
            {
                "fecha": datetime.now(
                    timezone.utc
                ).isoformat(),
                "servicio": "api-publica",
                "trace_id": trace_id,
                "metodo": request.method,
                "ruta": (
                    request.scope["route"].path
                    if request.scope.get("route")
                    else "ruta-no-identificada"
                ),
                "codigo_estado": respuesta.status_code,
                "duracion_ms": duracion
            },
            ensure_ascii=False
        )
    )

    return respuesta


# Comunicación con microservicios
async def solicitar_servicio(
    request: Request,
    servicio: str,
    metodo: str,
    ruta: str,
    cuerpo: bytes | None = None,
    parametros=None
):

    url_base = settings.servicios.get(servicio)

    if not url_base:

        raise HTTPException(
            status_code=404,
            detail="Microservicio no encontrado"
        )

    url = f"{url_base}{ruta}"

    headers = {
        "X-Trace-ID": request.state.trace_id,
        "Accept": "application/json"
    }

    if servicio in {"triage", "signos-vitales"}:
        autorizacion = request.headers.get("Authorization")
        if autorizacion:
            headers["Authorization"] = autorizacion

    if cuerpo is not None:

        headers["Content-Type"] = "application/json"

    try:

        respuesta = await request.app.state.cliente_http.request(
            method=metodo,
            url=url,
            content=cuerpo,
            params=parametros,
            headers=headers
        )

        return respuesta

    except httpx.TimeoutException:

        raise HTTPException(
            status_code=504,
            detail=f"Tiempo de espera agotado en {servicio}"
        )

    except httpx.RequestError:

        raise HTTPException(
            status_code=503,
            detail=f"Microservicio de {servicio} no disponible"
        )


# Reenviar respuesta del microservicio
def reenviar_respuesta(respuesta):

    if respuesta.status_code >= 500:

        return JSONResponse(
            status_code=502,
            content={
                "detail": "Error interno del microservicio"
            }
        )

    return Response(
        content=respuesta.content,
        status_code=respuesta.status_code,
        media_type="application/json"
    )


# Inicio de la API pública
@app.get("/")
def inicio():

    return {
        "servicio": settings.APP_NAME,
        "estado": "Funcionando",
        "version": settings.APP_VERSION,
        "arquitectura": "Microservicios",
        "autenticacion": "JWT RS256",
        "microservicios": list(settings.servicios)
    }


# Inicio de sesión
@app.post("/api/auth/login")
def iniciar_sesion(datos: LoginRequest, request: Request):
    limitar(request, 'login', datos.usuario)
    return respuesta_login(autenticar_usuario(datos.usuario, datos.contrasena))


# Consultar usuario autenticado
@app.get("/api/auth/me")
def usuario_actual(
    usuario: dict = Depends(
        obtener_usuario_actual
    )
):

    return usuario


# Verificar estado individual
async def verificar_servicio(
    request: Request,
    servicio: str
):

    try:

        respuesta = await solicitar_servicio(
            request,
            servicio,
            "GET",
            "/health"
        )

        return {
            "servicio": servicio,
            "estado": (
                "healthy"
                if respuesta.status_code == 200
                else "unhealthy"
            ),
            "codigo": respuesta.status_code
        }

    except HTTPException as error:

        return {
            "servicio": servicio,
            "estado": "unavailable",
            "codigo": error.status_code
        }


# Verificar que la API está funcionando
@app.get("/health")
def health():

    return {
        "servicio": "api-publica",
        "estado": "healthy"
    }


# Verificar disponibilidad de microservicios
@app.get("/health/ready")
async def readiness(request: Request):

    resultados = await asyncio.gather(
        *[
            verificar_servicio(request, servicio)
            for servicio in settings.servicios
        ]
    )

    disponibles = all(
        resultado["estado"] == "healthy"
        for resultado in resultados
    )

    return JSONResponse(
        status_code=200 if disponibles else 503,
        content={
            "servicio": "api-publica",
            "estado": (
                "ready"
                if disponibles
                else "degraded"
            ),
            "microservicios": resultados,
            "trace_id": request.state.trace_id
        }
    )


# Consultar información para el dashboard
async def consultar_dashboard(
    request: Request,
    servicio: str,
    ruta: str
):

    try:

        respuesta = await solicitar_servicio(
            request,
            servicio,
            "GET",
            ruta
        )

        if respuesta.status_code != 200:

            return {
                "disponible": False,
                "datos": None
            }

        return {
            "disponible": True,
            "datos": respuesta.json()
        }

    except (HTTPException, ValueError):

        return {
            "disponible": False,
            "datos": None
        }


# Dashboard general del hospital
@app.get("/api/dashboard")
async def dashboard(
    request: Request,
    usuario: dict = Depends(
        obtener_usuario_actual
    )
):

    resultados = await asyncio.gather(

        consultar_dashboard(
            request,
            "pacientes",
            "/api/pacientes"
        ),

        consultar_dashboard(
            request,
            "camas",
            "/api/camas/resumen"
        ),

        consultar_dashboard(
            request,
            "medicamentos",
            "/api/medicamentos"
        ),

        consultar_dashboard(
            request,
            "hospitalizaciones",
            "/api/hospitalizaciones/resumen"
        )
    )

    pacientes, camas, medicamentos, hospitalizaciones = resultados

    resumen_pacientes = None

    if pacientes["disponible"]:

        registros = pacientes["datos"]

        resumen_pacientes = {
            "total": len(registros),
            "activos": sum(
                1 for p in registros
                if p.get("activo")
            ),
            "inactivos": sum(
                1 for p in registros
                if not p.get("activo")
            )
        }

    resumen_medicamentos = None

    if medicamentos["disponible"]:

        registros = medicamentos["datos"]

        resumen_medicamentos = {
            "total": len(registros),
            "pendientes": sum(
                1 for m in registros
                if m.get("estado") == "Pendiente"
            ),
            "administrados": sum(
                1 for m in registros
                if m.get("estado") == "Administrado"
            ),
            "cancelados": sum(
                1 for m in registros
                if m.get("estado") == "Cancelado"
            )
        }

    completo = all(
        resultado["disponible"]
        for resultado in resultados
    )

    return {
        "estado": (
            "completo"
            if completo
            else "degradado"
        ),
        "pacientes": {
            "disponible": pacientes["disponible"],
            "datos": resumen_pacientes
        },
        "camas": camas,
        "medicamentos": {
            "disponible": medicamentos["disponible"],
            "datos": resumen_medicamentos
        },
        "hospitalizaciones": hospitalizaciones,
        "trace_id": request.state.trace_id
    }


# ==================================================
# PERMISOS POR MÓDULO
# ==================================================

PERMISOS = {

    "pacientes": {
        "GET": {
            ADMIN, MEDICO, ENFERMERIA, RECEPCION
        },
        "POST": {
            ADMIN, RECEPCION
        },
        "PUT": {
            ADMIN, RECEPCION
        },
        "PATCH": {
            ADMIN
        }
    },

    "camas": {
        "GET": {
            ADMIN, MEDICO, ENFERMERIA, RECEPCION
        },
        "POST": {
            ADMIN
        },
        "PUT": {
            ADMIN
        },
        "PATCH": {
            ADMIN
        }
    },

    "medicamentos": {
        "GET": {
            ADMIN, MEDICO, ENFERMERIA
        },
        "POST": {
            ADMIN, MEDICO
        },
        "PUT": {
            ADMIN, MEDICO
        },
        "PATCH": {
            ADMIN, MEDICO, ENFERMERIA
        }
    },

    "hospitalizaciones": {
        "GET": {
            ADMIN, MEDICO, ENFERMERIA, RECEPCION
        },
        "POST": {
            ADMIN, MEDICO
        },
        "PUT": {
            ADMIN, MEDICO
        },
        "PATCH": {
            ADMIN, MEDICO
        }
    },
    "triage": {
        "GET": {ADMIN, MEDICO, ENFERMERIA},
        "POST": {ADMIN, MEDICO, ENFERMERIA}
    },
    "signos-vitales": {
        "GET": {ADMIN, MEDICO, ENFERMERIA},
        "POST": {ADMIN, MEDICO, ENFERMERIA}
    }
}


# Validar permisos de acceso
def validar_permisos(
    servicio: str,
    metodo: str,
    ruta: str,
    usuario: dict
):

    permisos_servicio = PERMISOS.get(servicio)

    if permisos_servicio is None:

        raise HTTPException(
            status_code=404,
            detail="Módulo no encontrado"
        )

    roles_permitidos = permisos_servicio.get(
        metodo,
        set()
    )

    if usuario["rol"] not in roles_permitidos:

        raise HTTPException(
            status_code=403,
            detail="No tiene permisos para esta operación"
        )

    if (
        servicio == "medicamentos"
        and metodo == "PATCH"
        and ruta.endswith("/cancelar")
        and usuario["rol"] not in {ADMIN, MEDICO}
    ):

        raise HTTPException(
            status_code=403,
            detail="No tiene permisos para cancelar medicamentos"
        )


# Validar segmentos de las rutas
def construir_ruta(
    servicio: str,
    ruta: str = ""
):

    if servicio not in settings.servicios:

        raise HTTPException(
            status_code=404,
            detail="Microservicio no encontrado"
        )

    if not ruta:

        return f"/api/{servicio}"

    segmentos = ruta.split("/")

    if any(
        segmento in {"", ".", ".."}
        or "\\" in segmento
        or "%" in segmento
        for segmento in segmentos
    ):

        raise HTTPException(
            status_code=400,
            detail="Ruta no válida"
        )

    ruta_segura = "/".join(
        quote(segmento, safe="")
        for segmento in segmentos
    )

    return f"/api/{servicio}/{ruta_segura}"


# Reenviar solicitudes autorizadas
async def procesar_solicitud(
    request: Request,
    servicio: str,
    ruta: str,
    usuario: dict
):

    metodo = request.method

    validar_permisos(
        servicio,
        metodo,
        ruta,
        usuario
    )

    ruta_destino = construir_ruta(
        servicio,
        ruta
    )

    cuerpo = None

    if metodo in {"POST", "PUT", "PATCH"}:

        cuerpo = await request.body()

        if len(cuerpo) > 65536:

            raise HTTPException(
                status_code=413,
                detail="Solicitud demasiado grande"
            )

    if servicio in {"triage", "signos-vitales"} and metodo == "POST" and not ruta:
        try:
            datos = json.loads(cuerpo)
            documento = datos.get("documento_paciente") if isinstance(datos, dict) else None
        except (ValueError, TypeError):
            raise HTTPException(422, "JSON no válido")
        if not isinstance(documento, str) or not documento.strip() or len(documento) > 30:
            raise HTTPException(422, "Documento del paciente no válido")
        documento = documento.strip()
        if documento in {".", ".."} or any(c in documento for c in ("/", "\\", "%")):
            raise HTTPException(422, "Documento del paciente no válido")
        paciente = await solicitar_servicio(
            request, "pacientes", "GET", f"/api/pacientes/{quote(documento, safe='')}"
        )
        if paciente.status_code == 404:
            raise HTTPException(404, "Paciente no encontrado")
        if paciente.status_code != 200:
            raise HTTPException(503, "No se pudo verificar el paciente")
        if not paciente.json().get("activo"):
            raise HTTPException(409, "El paciente está inactivo")
        datos["documento_paciente"] = documento
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")

    respuesta = await solicitar_servicio(
        request=request,
        servicio=servicio,
        metodo=metodo,
        ruta=ruta_destino,
        cuerpo=cuerpo,
        parametros=list(
            request.query_params.multi_items()
        )
    )

    return reenviar_respuesta(respuesta)


# Gestión de cuentas (demostración académica local)
from database import obtener_conexion, inicializar_base_datos
from security import (autenticar_usuario, usuario_publico, generar_hash,
    validar_contrasena, validar_pregunta_seguridad, generar_hash_respuesta,
    verificar_respuesta_seguridad, verificar_contrasena, PREGUNTAS_SEGURIDAD, ROLES_VALIDOS)
from psycopg.errors import UniqueViolation
from threading import Lock
from collections import OrderedDict

intentos = OrderedDict()
cerrojo = Lock()

def limitar(request: Request, operacion: str, usuario: str):
    # Límite local por IP y operación; no distribuido.
    clave = (request.client.host if request.client else 'local', operacion)
    ahora = time.monotonic()
    with cerrojo:
        inicio, cantidad = intentos.get(clave, (ahora, 0))
        if ahora - inicio >= 300:
            inicio, cantidad = ahora, 0
        if cantidad >= 10:
            raise HTTPException(429, 'Demasiados intentos. Espera cinco minutos.')
        intentos[clave] = (inicio, cantidad + 1)
        intentos.move_to_end(clave)
        if len(intentos) > 10000:
            intentos.popitem(last=False)

class RegistroRequest(BaseModel):
    usuario: str = Field(min_length=1, max_length=100)
    nombre_completo: str = Field(min_length=1, max_length=150)
    contrasena: str = Field(min_length=4, max_length=128)
    pregunta_seguridad: str = Field(max_length=250)
    respuesta_seguridad: str = Field(min_length=4, max_length=250)

class RecuperacionRequest(BaseModel):
    usuario: str = Field(min_length=1, max_length=100)
    respuesta_seguridad: str = Field(max_length=250)
    nueva_contrasena: str = Field(min_length=4, max_length=128)

class PreguntaRequest(BaseModel):
    contrasena_actual: str = Field(max_length=256)
    pregunta_seguridad: str = Field(max_length=250)
    respuesta_seguridad: str = Field(min_length=4, max_length=250)

class ClaveRequest(BaseModel):
    nueva_contrasena: str = Field(min_length=4, max_length=128)

class CambioClaveRequest(ClaveRequest):
    contrasena_actual: str = Field(max_length=256)

class RolRequest(BaseModel):
    rol: str


def respuesta_login(registro):
    return {**registro, 'access_token': crear_token(registro['usuario'], registro['rol']),
            'token_type': 'bearer', 'expires_in': settings.JWT_EXPIRATION_MINUTES * 60}

@app.get('/api/auth/preguntas')
def preguntas():
    return PREGUNTAS_SEGURIDAD

@app.post('/api/auth/registro', status_code=201)
def registro(datos: RegistroRequest, request: Request):
    limitar(request, 'registro', datos.usuario)
    nombre, usuario = datos.nombre_completo.strip(), datos.usuario.strip()
    if not nombre or not usuario:
        raise HTTPException(400, 'Completa los datos del usuario')
    validar_contrasena(datos.contrasena)
    validar_pregunta_seguridad(datos.pregunta_seguridad)
    clave = generar_hash(datos.contrasena)
    respuesta = generar_hash_respuesta(datos.respuesta_seguridad)
    try:
        with obtener_conexion() as c:
            fila = c.execute('''INSERT INTO usuarios (usuario,nombre_completo,contrasena_hash,rol,pregunta_seguridad,respuesta_seguridad_hash,ultimo_acceso)
                VALUES (%s,%s,%s,%s,%s,%s,CURRENT_TIMESTAMP) RETURNING *''',
                (usuario,nombre,clave,RECEPCION,datos.pregunta_seguridad,respuesta)).fetchone()
            c.execute('INSERT INTO notificaciones (usuario_id,titulo,mensaje,tipo) VALUES (%s,%s,%s,%s)',
                (fila['id'],'Nuevo usuario',f'{nombre} se ha registrado','registro'))
    except UniqueViolation:
        raise HTTPException(409, 'El usuario ya existe')
    return respuesta_login(usuario_publico(fila))

@app.get('/api/auth/pregunta/{usuario}')
def consultar_pregunta(usuario: str, request: Request):
    limitar(request, 'pregunta', usuario)
    with obtener_conexion() as c:
        fila = c.execute('SELECT pregunta_seguridad FROM usuarios WHERE LOWER(usuario)=LOWER(%s) AND activo', (usuario.strip(),)).fetchone()
    if not fila or not fila['pregunta_seguridad']:
        raise HTTPException(404, 'Recuperación no disponible')
    return fila

@app.post('/api/auth/recuperar')
def recuperar(datos: RecuperacionRequest, request: Request):
    limitar(request, 'recuperar', datos.usuario)
    validar_contrasena(datos.nueva_contrasena)
    with obtener_conexion() as c:
        fila = c.execute('SELECT * FROM usuarios WHERE LOWER(usuario)=LOWER(%s) FOR UPDATE', (datos.usuario.strip(),)).fetchone()
        if not fila or not fila['activo'] or not verificar_respuesta_seguridad(datos.respuesta_seguridad, fila['respuesta_seguridad_hash']):
            raise HTTPException(400, 'No se pudo verificar la respuesta')
        c.execute('UPDATE usuarios SET contrasena_hash=%s, version_clave=version_clave+1, fecha_actualizacion=CURRENT_TIMESTAMP WHERE id=%s', (generar_hash(datos.nueva_contrasena),fila['id']))
    return {'mensaje':'Contraseña actualizada'}

@app.put('/api/auth/pregunta')
def cambiar_pregunta(datos: PreguntaRequest, usuario: dict = Depends(obtener_usuario_actual)):
    validar_pregunta_seguridad(datos.pregunta_seguridad)
    with obtener_conexion() as c:
        fila = c.execute('SELECT * FROM usuarios WHERE id=%s FOR UPDATE',(usuario['id'],)).fetchone()
        if not fila or not fila['activo'] or not verificar_contrasena(datos.contrasena_actual,fila['contrasena_hash']):
            raise HTTPException(400,'Contraseña incorrecta')
        c.execute('UPDATE usuarios SET pregunta_seguridad=%s,respuesta_seguridad_hash=%s,fecha_actualizacion=CURRENT_TIMESTAMP WHERE id=%s', (datos.pregunta_seguridad,generar_hash_respuesta(datos.respuesta_seguridad),usuario['id']))
    return {'mensaje':'Pregunta actualizada'}

@app.put('/api/auth/contrasena')
def cambiar_clave(datos: CambioClaveRequest, usuario: dict = Depends(obtener_usuario_actual)):
    validar_contrasena(datos.nueva_contrasena)
    with obtener_conexion() as c:
        fila = c.execute('SELECT * FROM usuarios WHERE id=%s FOR UPDATE',(usuario['id'],)).fetchone()
        if not fila or not fila['activo'] or not verificar_contrasena(datos.contrasena_actual,fila['contrasena_hash']):
            raise HTTPException(400,'Contraseña incorrecta')
        c.execute('UPDATE usuarios SET contrasena_hash=%s,version_clave=version_clave+1,fecha_actualizacion=CURRENT_TIMESTAMP WHERE id=%s',(generar_hash(datos.nueva_contrasena),usuario['id']))
    return {'mensaje':'Contraseña actualizada. Inicia sesión nuevamente'}

admin_requerido = requerir_roles(ADMIN)

class CrearUsuarioRequest(BaseModel):
    usuario: str = Field(min_length=1, max_length=100)
    nombre_completo: str = Field(min_length=1, max_length=150)
    contrasena: str = Field(min_length=4, max_length=128)
    rol: str

@app.post('/api/usuarios', status_code=201)
def crear_usuario(datos: CrearUsuarioRequest, admin: dict = Depends(admin_requerido)):
    usuario = datos.usuario.strip()
    nombre = datos.nombre_completo.strip()
    if not usuario or not nombre or datos.rol not in ROLES_VALIDOS:
        raise HTTPException(400, 'Datos o rol no válidos')
    validar_contrasena(datos.contrasena)
    clave = generar_hash(datos.contrasena)
    try:
        with obtener_conexion() as c:
            fila = c.execute(
                "INSERT INTO usuarios (usuario,nombre_completo,contrasena_hash,rol,activo) VALUES (%s,%s,%s,%s,TRUE) RETURNING *",
                (usuario,nombre,clave,datos.rol)
            ).fetchone()
    except UniqueViolation:
        raise HTTPException(409, 'El usuario ya existe')
    return {'mensaje': 'Usuario creado correctamente', 'usuario': usuario_publico(fila)}

@app.get('/api/usuarios')
def listar_usuarios(admin: dict = Depends(admin_requerido)):
    with obtener_conexion() as c:
        return [usuario_publico(f) for f in c.execute('SELECT * FROM usuarios ORDER BY id').fetchall()]

def objetivo(c, usuario_id, admin):
    fila = c.execute('SELECT * FROM usuarios WHERE id=%s FOR UPDATE',(usuario_id,)).fetchone()
    if not fila:
        raise HTTPException(404,'Usuario no encontrado')
    if fila['id']==admin['id'] or fila['usuario'].casefold()==settings.ADMIN_USERNAME.casefold():
        raise HTTPException(400,'No puedes modificar esta cuenta desde administración')
    return fila

@app.patch('/api/usuarios/{usuario_id}/rol')
def cambiar_rol(usuario_id: int, datos: RolRequest, admin: dict = Depends(admin_requerido)):
    if datos.rol not in ROLES_VALIDOS:
        raise HTTPException(400,'Rol no válido')
    with obtener_conexion() as c:
        objetivo(c,usuario_id,admin)
        c.execute('UPDATE usuarios SET rol=%s,version_clave=version_clave+1,fecha_actualizacion=CURRENT_TIMESTAMP WHERE id=%s',(datos.rol,usuario_id))
    return {'mensaje':'Rol actualizado'}

def estado_usuario(usuario_id, activo, admin):
    with obtener_conexion() as c:
        objetivo(c,usuario_id,admin)
        c.execute('UPDATE usuarios SET activo=%s,version_clave=version_clave+1,fecha_actualizacion=CURRENT_TIMESTAMP WHERE id=%s',(activo,usuario_id))
    return {'mensaje':'Usuario reactivado' if activo else 'Usuario desactivado'}

@app.patch('/api/usuarios/{usuario_id}/inactivar')
def inactivar(usuario_id: int, admin: dict = Depends(admin_requerido)):
    return estado_usuario(usuario_id,False,admin)

@app.patch('/api/usuarios/{usuario_id}/reactivar')
def reactivar(usuario_id: int, admin: dict = Depends(admin_requerido)):
    return estado_usuario(usuario_id,True,admin)

@app.put('/api/usuarios/{usuario_id}/contrasena')
def clave_admin(usuario_id: int, datos: ClaveRequest, admin: dict = Depends(admin_requerido)):
    validar_contrasena(datos.nueva_contrasena)
    with obtener_conexion() as c:
        objetivo(c,usuario_id,admin)
        c.execute('UPDATE usuarios SET contrasena_hash=%s,version_clave=version_clave+1,fecha_actualizacion=CURRENT_TIMESTAMP WHERE id=%s',(generar_hash(datos.nueva_contrasena),usuario_id))
    return {'mensaje':'Contraseña actualizada'}

@app.delete('/api/usuarios/{usuario_id}')
def eliminar(usuario_id: int, admin: dict = Depends(admin_requerido)):
    with obtener_conexion() as c:
        objetivo(c,usuario_id,admin)
        c.execute('DELETE FROM usuarios WHERE id=%s',(usuario_id,))
    return {'mensaje':'Usuario eliminado'}

@app.get('/api/notificaciones')
def notificaciones(admin: dict = Depends(admin_requerido)):
    with obtener_conexion() as c:
        return c.execute('SELECT * FROM notificaciones ORDER BY fecha_creacion DESC LIMIT 200').fetchall()

@app.patch('/api/notificaciones/{notificacion_id}/leer')
def leer(notificacion_id: int, admin: dict = Depends(admin_requerido)):
    with obtener_conexion() as c:
        fila = c.execute('UPDATE notificaciones SET leida=TRUE WHERE id=%s RETURNING id',(notificacion_id,)).fetchone()
        if not fila:
            raise HTTPException(404,'Notificación no encontrada')
    return {'mensaje':'Notificación leída'}


# Rutas principales de los microservicios
@app.api_route(
    "/api/{servicio}",
    methods=["GET", "POST"]
)
async def acceso_microservicio(
    servicio: str,
    request: Request,
    usuario: dict = Depends(
        obtener_usuario_actual
    )
):

    return await procesar_solicitud(
        request,
        servicio,
        "",
        usuario
    )


# Rutas específicas de los microservicios
@app.api_route(
    "/api/{servicio}/{ruta:path}",
    methods=["GET", "POST", "PUT", "PATCH"]
)
async def acceso_operaciones(
    servicio: str,
    ruta: str,
    request: Request,
    usuario: dict = Depends(
        obtener_usuario_actual
    )
):

    return await procesar_solicitud(
        request,
        servicio,
        ruta,
        usuario
    )