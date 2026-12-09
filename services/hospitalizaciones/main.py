import os
from datetime import datetime, timezone
from contextlib import asynccontextmanager

import httpx

from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy import text, func
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from database import Base, engine, get_db
from models import Hospitalizacion
from schemas import (
    HospitalizacionCreate,
    HospitalizacionUpdate,
    HospitalizacionAlta,
    HospitalizacionResponse,
    HospitalizacionResumen
)


# Direcciones de los microservicios
PACIENTES_URL = os.getenv(
    "PACIENTES_URL",
    "http://pacientes:8000"
).rstrip("/")

CAMAS_URL = os.getenv(
    "CAMAS_URL",
    "http://camas:8000"
).rstrip("/")

TIMEOUT = 10.0


# Crear tablas al iniciar
@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="SGH - Microservicio de Hospitalizaciones",
    description="Gestión de ingresos, hospitalizaciones y altas médicas",
    version="1.0.0",
    lifespan=lifespan
)


# Comunicación entre microservicios
def consultar_servicio(url: str, servicio: str):

    try:
        respuesta = httpx.get(
            url,
            timeout=TIMEOUT
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail=f"Microservicio de {servicio} no disponible"
        )

    if respuesta.status_code == 404:
        raise HTTPException(
            status_code=404,
            detail=f"Registro no encontrado en {servicio}"
        )

    if respuesta.status_code != 200:
        raise HTTPException(
            status_code=502,
            detail=f"Error al consultar el servicio de {servicio}"
        )

    return respuesta.json()


# Validar paciente
def validar_paciente(documento: str):

    paciente = consultar_servicio(
        f"{PACIENTES_URL}/api/pacientes/{documento}",
        "pacientes"
    )

    if not paciente.get("activo", False):
        raise HTTPException(
            status_code=409,
            detail="El paciente se encuentra inactivo"
        )

    return paciente


# Consultar cama
def consultar_cama(id_cama: int):

    return consultar_servicio(
        f"{CAMAS_URL}/api/camas/{id_cama}",
        "camas"
    )


# Validar disponibilidad de cama
def validar_cama(id_cama: int):

    cama = consultar_cama(id_cama)

    if cama.get("estado") != "Disponible":
        raise HTTPException(
            status_code=409,
            detail="La cama no se encuentra disponible"
        )

    return cama


# Cambiar estado de una cama
def cambiar_estado_cama(
    id_cama: int,
    estado: str
):

    try:

        respuesta = httpx.patch(
            f"{CAMAS_URL}/api/camas/{id_cama}/estado",
            json={"estado": estado},
            timeout=TIMEOUT
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail="No fue posible comunicarse con el servicio de camas"
        )

    if respuesta.status_code == 404:
        raise HTTPException(
            status_code=404,
            detail="Cama no encontrada"
        )

    if respuesta.status_code == 409:
        raise HTTPException(
            status_code=409,
            detail="No fue posible cambiar el estado de la cama"
        )

    if respuesta.status_code != 200:
        raise HTTPException(
            status_code=502,
            detail="Error al actualizar el estado de la cama"
        )

    return respuesta.json()


# Inicio del microservicio
@app.get("/")
def inicio():

    return {
        "servicio": "Microservicio de Hospitalizaciones",
        "estado": "Funcionando",
        "version": "1.0.0"
    }


# Verificar conexión con PostgreSQL
@app.get("/health")
@app.get("/health/ready")
def health(db: Session = Depends(get_db)):

    try:

        db.execute(text("SELECT 1"))

        return {
            "servicio": "hospitalizaciones",
            "estado": "healthy",
            "base_datos": "PostgreSQL",
            "conexion": "Correcta"
        }

    except Exception:

        raise HTTPException(
            status_code=503,
            detail="Error de conexión con PostgreSQL"
        )


# Listar hospitalizaciones
@app.get(
    "/api/hospitalizaciones",
    response_model=list[HospitalizacionResponse]
)
def listar_hospitalizaciones(
    db: Session = Depends(get_db)
):

    return db.query(Hospitalizacion).order_by(
        Hospitalizacion.id_hospitalizacion.desc()
    ).all()


# Resumen general
@app.get(
    "/api/hospitalizaciones/resumen",
    response_model=HospitalizacionResumen
)
def resumen_hospitalizaciones(
    db: Session = Depends(get_db)
):

    resultados = dict(
        db.query(
            Hospitalizacion.estado,
            func.count(
                Hospitalizacion.id_hospitalizacion
            )
        ).group_by(
            Hospitalizacion.estado
        ).all()
    )

    activas = resultados.get("Activa", 0)
    finalizadas = resultados.get("Finalizada", 0)

    return {
        "total_hospitalizaciones": activas + finalizadas,
        "activas": activas,
        "finalizadas": finalizadas
    }


# Listar hospitalizaciones activas
@app.get(
    "/api/hospitalizaciones/activas",
    response_model=list[HospitalizacionResponse]
)
def hospitalizaciones_activas(
    db: Session = Depends(get_db)
):

    return db.query(Hospitalizacion).filter(
        Hospitalizacion.estado == "Activa"
    ).order_by(
        Hospitalizacion.fecha_ingreso.desc()
    ).all()


# Listar hospitalizaciones finalizadas
@app.get(
    "/api/hospitalizaciones/finalizadas",
    response_model=list[HospitalizacionResponse]
)
def hospitalizaciones_finalizadas(
    db: Session = Depends(get_db)
):

    return db.query(Hospitalizacion).filter(
        Hospitalizacion.estado == "Finalizada"
    ).order_by(
        Hospitalizacion.fecha_alta.desc()
    ).all()


# Consultar historial de un paciente
@app.get(
    "/api/hospitalizaciones/paciente/{documento}",
    response_model=list[HospitalizacionResponse]
)
def historial_paciente(
    documento: str,
    db: Session = Depends(get_db)
):

    return db.query(Hospitalizacion).filter(
        Hospitalizacion.documento_paciente == documento
    ).order_by(
        Hospitalizacion.fecha_ingreso.desc()
    ).all()


# Registrar hospitalización
@app.post(
    "/api/hospitalizaciones",
    response_model=HospitalizacionResponse,
    status_code=201
)
def registrar_hospitalizacion(
    datos: HospitalizacionCreate,
    db: Session = Depends(get_db)
):

    validar_paciente(
        datos.documento_paciente
    )

    cama_ocupada = False

    try:

        # Serializar las asignaciones de hospitalizaciones
        db.execute(
            text(
                "LOCK TABLE hospitalizaciones "
                "IN SHARE ROW EXCLUSIVE MODE"
            )
        )

        paciente_hospitalizado = db.query(
            Hospitalizacion
        ).filter(
            Hospitalizacion.documento_paciente
            == datos.documento_paciente,

            Hospitalizacion.estado == "Activa"
        ).first()

        if paciente_hospitalizado:

            raise HTTPException(
                status_code=409,
                detail="El paciente ya tiene una hospitalización activa"
            )

        cama_asignada = db.query(
            Hospitalizacion
        ).filter(
            Hospitalizacion.id_cama == datos.id_cama,
            Hospitalizacion.estado == "Activa"
        ).first()

        if cama_asignada:

            raise HTTPException(
                status_code=409,
                detail="La cama ya está asignada a una hospitalización"
            )

        validar_cama(datos.id_cama)

        nueva_hospitalizacion = Hospitalizacion(
            documento_paciente=datos.documento_paciente,
            id_cama=datos.id_cama,
            diagnostico=datos.diagnostico,
            observaciones=datos.observaciones,
            estado="Activa"
        )

        db.add(nueva_hospitalizacion)

        # Validar restricciones antes de ocupar la cama
        db.flush()

        cambiar_estado_cama(
            datos.id_cama,
            "Ocupada"
        )

        cama_ocupada = True

        db.commit()

    except Exception as error:

        db.rollback()

        # Intentar compensar si la cama fue ocupada
        # pero no se completó el registro
        if cama_ocupada:

            try:

                cambiar_estado_cama(
                    datos.id_cama,
                    "Disponible"
                )

            except Exception:

                raise HTTPException(
                    status_code=503,
                    detail=(
                        "No se pudo completar la hospitalización "
                        "ni restaurar el estado de la cama. "
                        "Se requiere revisión administrativa."
                    )
                )

        if isinstance(error, HTTPException):
            raise error

        if isinstance(error, IntegrityError):

            raise HTTPException(
                status_code=409,
                detail="Conflicto al registrar la hospitalización"
            )

        raise HTTPException(
            status_code=500,
            detail="Error al registrar la hospitalización"
        )

    db.refresh(nueva_hospitalizacion)

    return nueva_hospitalizacion


# Buscar hospitalización por identificador
@app.get(
    "/api/hospitalizaciones/{id_hospitalizacion}",
    response_model=HospitalizacionResponse
)
def buscar_hospitalizacion(
    id_hospitalizacion: int,
    db: Session = Depends(get_db)
):

    hospitalizacion = db.get(
        Hospitalizacion,
        id_hospitalizacion
    )

    if not hospitalizacion:

        raise HTTPException(
            status_code=404,
            detail="Hospitalización no encontrada"
        )

    return hospitalizacion


# Actualizar hospitalización
@app.put(
    "/api/hospitalizaciones/{id_hospitalizacion}",
    response_model=HospitalizacionResponse
)
def actualizar_hospitalizacion(
    id_hospitalizacion: int,
    datos: HospitalizacionUpdate,
    db: Session = Depends(get_db)
):

    hospitalizacion = db.query(
        Hospitalizacion
    ).filter(
        Hospitalizacion.id_hospitalizacion
        == id_hospitalizacion
    ).with_for_update().first()

    if not hospitalizacion:

        raise HTTPException(
            status_code=404,
            detail="Hospitalización no encontrada"
        )

    if hospitalizacion.estado != "Activa":

        raise HTTPException(
            status_code=409,
            detail="No se puede modificar una hospitalización finalizada"
        )

    hospitalizacion.diagnostico = datos.diagnostico
    hospitalizacion.observaciones = datos.observaciones

    db.commit()
    db.refresh(hospitalizacion)

    return hospitalizacion


# Registrar alta médica
@app.patch(
    "/api/hospitalizaciones/{id_hospitalizacion}/alta",
    response_model=HospitalizacionResponse
)
def registrar_alta(
    id_hospitalizacion: int,
    datos: HospitalizacionAlta,
    db: Session = Depends(get_db)
):

    hospitalizacion = db.query(
        Hospitalizacion
    ).filter(
        Hospitalizacion.id_hospitalizacion
        == id_hospitalizacion
    ).with_for_update().first()

    if not hospitalizacion:

        raise HTTPException(
            status_code=404,
            detail="Hospitalización no encontrada"
        )

    if hospitalizacion.estado != "Activa":

        raise HTTPException(
            status_code=409,
            detail="La hospitalización ya fue finalizada"
        )

    id_cama = hospitalizacion.id_cama

    cama = consultar_cama(id_cama)

    if cama.get("estado") != "Ocupada":

        raise HTTPException(
            status_code=409,
            detail="El estado de la cama requiere revisión administrativa"
        )

    cama_liberada = False

    try:

        hospitalizacion.fecha_alta = datetime.now(
            timezone.utc
        )

        hospitalizacion.motivo_alta = datos.motivo_alta
        hospitalizacion.estado = "Finalizada"

        db.flush()

        cambiar_estado_cama(
            id_cama,
            "Limpieza"
        )

        cama_liberada = True

        db.commit()

    except Exception as error:

        db.rollback()

        # Intentar restaurar la cama si falla el alta
        if cama_liberada:

            try:

                cambiar_estado_cama(
                    id_cama,
                    "Ocupada"
                )

            except Exception:

                raise HTTPException(
                    status_code=503,
                    detail=(
                        "No se pudo completar el alta "
                        "ni restaurar el estado de la cama. "
                        "Se requiere revisión administrativa."
                    )
                )

        if isinstance(error, HTTPException):
            raise error

        raise HTTPException(
            status_code=500,
            detail="Error al registrar el alta médica"
        )

    db.refresh(hospitalizacion)

    return hospitalizacion