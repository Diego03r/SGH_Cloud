import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone, timedelta
from urllib.parse import quote

import httpx

from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from database import Base, engine, get_db
from models import Medicamento
from schemas import (
    MedicamentoCreate,
    MedicamentoUpdate,
    MedicamentoResponse,
    MedicamentoAlerta,
    MedicamentoResumen
)


# Configuración de comunicación entre microservicios
PACIENTES_URL = os.getenv(
    "PACIENTES_URL",
    "http://pacientes:8000"
).rstrip("/")

DIAS_ALERTA = 30

ZONA_COLOMBIA = timezone(timedelta(hours=-5))


# Obtener fecha actual de Colombia
def fecha_actual():

    return datetime.now(ZONA_COLOMBIA).date()


# Crear y actualizar tablas al iniciar
@asynccontextmanager
async def lifespan(app: FastAPI):

    Base.metadata.create_all(bind=engine)

    # Actualizar la tabla sin eliminar registros existentes
    with engine.begin() as conexion:

        conexion.execute(
            text(
                """
                ALTER TABLE medicamentos
                ADD COLUMN IF NOT EXISTS via_administracion
                VARCHAR(100)
                NOT NULL
                DEFAULT 'Sin registrar'
                """
            )
        )

        conexion.execute(
            text(
                """
                ALTER TABLE medicamentos
                ADD COLUMN IF NOT EXISTS observaciones
                TEXT
                NOT NULL
                DEFAULT ''
                """
            )
        )

    yield


app = FastAPI(
    title="SGH - Microservicio de Medicamentos",
    description="Gestión de medicamentos y control de vencimientos",
    version="1.0.0",
    lifespan=lifespan
)


# Verificar paciente en el microservicio de pacientes
def verificar_paciente(documento: str):

    documento_seguro = quote(documento, safe="")

    try:

        respuesta = httpx.get(
            f"{PACIENTES_URL}/api/pacientes/{documento_seguro}",
            timeout=5.0
        )

    except httpx.RequestError:

        raise HTTPException(
            status_code=503,
            detail="Microservicio de pacientes no disponible"
        )

    if respuesta.status_code == 404:

        raise HTTPException(
            status_code=404,
            detail="El paciente no existe"
        )

    if respuesta.status_code != 200:

        raise HTTPException(
            status_code=503,
            detail="No fue posible verificar el paciente"
        )

    try:

        paciente = respuesta.json()

        if not isinstance(paciente, dict):

            raise ValueError("Respuesta inválida")

        if not isinstance(paciente.get("activo"), bool):

            raise ValueError("Estado del paciente inválido")

    except ValueError:

        raise HTTPException(
            status_code=502,
            detail="Respuesta inválida del servicio de pacientes"
        )

    if not paciente["activo"]:

        raise HTTPException(
            status_code=409,
            detail="El paciente se encuentra inactivo"
        )

    return paciente


# Calcular estado de vencimiento
def calcular_vencimiento(fecha_vencimiento):

    dias = (
        fecha_vencimiento - fecha_actual()
    ).days

    if dias < 0:

        estado = "Vencido"

    elif dias <= DIAS_ALERTA:

        estado = "Próximo a vencer"

    else:

        estado = "Vigente"

    return estado, dias


# Construir respuesta del medicamento
def construir_respuesta(medicamento):

    estado_vencimiento, dias = calcular_vencimiento(
        medicamento.fecha_vencimiento
    )

    return {
        "id_medicamento": medicamento.id_medicamento,
        "documento_paciente": medicamento.documento_paciente,
        "nombre": medicamento.nombre,
        "dosis": medicamento.dosis,
        "via_administracion": medicamento.via_administracion,
        "frecuencia": medicamento.frecuencia,
        "observaciones": medicamento.observaciones,
        "fecha_vencimiento": medicamento.fecha_vencimiento,
        "fecha_registro": medicamento.fecha_registro,
        "fecha_administracion": medicamento.fecha_administracion,
        "estado": medicamento.estado,
        "estado_vencimiento": estado_vencimiento,
        "dias_para_vencer": dias
    }


# Buscar medicamento y bloquear registro durante cambios
def obtener_medicamento(
    id_medicamento: int,
    db: Session,
    bloquear: bool = False
):

    consulta = db.query(Medicamento).filter(
        Medicamento.id_medicamento == id_medicamento
    )

    if bloquear:

        consulta = consulta.with_for_update()

    medicamento = consulta.first()

    if not medicamento:

        raise HTTPException(
            status_code=404,
            detail="Medicamento no encontrado"
        )

    return medicamento


# Inicio del microservicio
@app.get("/")
def inicio():

    return {
        "servicio": "Microservicio de Medicamentos",
        "estado": "Funcionando",
        "version": "1.0.0",
        "alerta_vencimiento_dias": DIAS_ALERTA
    }


# Verificar conexión con PostgreSQL
@app.get("/health")
def health(db: Session = Depends(get_db)):

    try:

        db.execute(text("SELECT 1"))

        return {
            "servicio": "medicamentos",
            "estado": "healthy",
            "base_datos": "PostgreSQL",
            "conexion": "Correcta"
        }

    except Exception:

        raise HTTPException(
            status_code=503,
            detail="Error de conexión con PostgreSQL"
        )


# Verificar comunicación con pacientes
@app.get("/health/pacientes")
def health_pacientes():

    try:

        respuesta = httpx.get(
            f"{PACIENTES_URL}/health",
            timeout=5.0
        )

        if respuesta.status_code != 200:

            raise HTTPException(
                status_code=503,
                detail="Microservicio de pacientes no disponible"
            )

        return {
            "origen": "medicamentos",
            "destino": "pacientes",
            "comunicacion": "Correcta"
        }

    except httpx.RequestError:

        raise HTTPException(
            status_code=503,
            detail="Error de comunicación con pacientes"
        )


# Listar medicamentos
@app.get(
    "/api/medicamentos",
    response_model=list[MedicamentoResponse]
)
def listar_medicamentos(
    db: Session = Depends(get_db)
):

    medicamentos = db.query(Medicamento).order_by(
        Medicamento.id_medicamento.desc()
    ).all()

    return [
        construir_respuesta(medicamento)
        for medicamento in medicamentos
    ]


# Consultar resumen de medicamentos
@app.get(
    "/api/medicamentos/resumen",
    response_model=MedicamentoResumen
)
def resumen_medicamentos(
    db: Session = Depends(get_db)
):

    medicamentos = db.query(Medicamento).all()

    resumen = {
        "total_medicamentos": len(medicamentos),
        "pendientes": 0,
        "administrados": 0,
        "cancelados": 0,
        "vigentes": 0,
        "proximos_a_vencer": 0,
        "vencidos": 0
    }

    for medicamento in medicamentos:

        if medicamento.estado == "Pendiente":

            resumen["pendientes"] += 1

        elif medicamento.estado == "Administrado":

            resumen["administrados"] += 1

        elif medicamento.estado == "Cancelado":

            resumen["cancelados"] += 1

        # Clasificar vigencia de medicamentos pendientes
        if medicamento.estado == "Pendiente":

            estado, dias = calcular_vencimiento(
                medicamento.fecha_vencimiento
            )

            if estado == "Vigente":

                resumen["vigentes"] += 1

            elif estado == "Próximo a vencer":

                resumen["proximos_a_vencer"] += 1

            elif estado == "Vencido":

                resumen["vencidos"] += 1

    return resumen


# Consultar alertas de vencimiento
@app.get(
    "/api/medicamentos/alertas",
    response_model=list[MedicamentoAlerta]
)
def alertas_medicamentos(
    db: Session = Depends(get_db)
):

    medicamentos = db.query(Medicamento).filter(
        Medicamento.estado == "Pendiente",
        Medicamento.fecha_vencimiento <= (
            fecha_actual() + timedelta(days=DIAS_ALERTA)
        )
    ).order_by(
        Medicamento.fecha_vencimiento
    ).all()

    alertas = []

    for medicamento in medicamentos:

        estado, dias = calcular_vencimiento(
            medicamento.fecha_vencimiento
        )

        if estado == "Vencido":

            mensaje = (
                f"{medicamento.nombre} venció hace "
                f"{abs(dias)} día(s). No administrar."
            )

        elif estado == "Próximo a vencer":

            if dias == 0:

                mensaje = (
                    f"{medicamento.nombre} vence hoy."
                )

            else:

                mensaje = (
                    f"{medicamento.nombre} vence en "
                    f"{dias} día(s)."
                )

        else:

            continue

        alertas.append({
            "id_medicamento": medicamento.id_medicamento,
            "documento_paciente": medicamento.documento_paciente,
            "nombre": medicamento.nombre,
            "fecha_vencimiento": medicamento.fecha_vencimiento,
            "dias_para_vencer": dias,
            "estado_vencimiento": estado,
            "mensaje": mensaje
        })

    return alertas


# Consultar medicamentos de un paciente
@app.get(
    "/api/medicamentos/paciente/{documento}",
    response_model=list[MedicamentoResponse]
)
def medicamentos_paciente(
    documento: str,
    db: Session = Depends(get_db)
):

    medicamentos = db.query(Medicamento).filter(
        Medicamento.documento_paciente == documento.strip()
    ).order_by(
        Medicamento.id_medicamento.desc()
    ).all()

    return [
        construir_respuesta(medicamento)
        for medicamento in medicamentos
    ]


# Registrar medicamento
@app.post(
    "/api/medicamentos",
    response_model=MedicamentoResponse,
    status_code=201
)
def registrar_medicamento(
    datos: MedicamentoCreate,
    db: Session = Depends(get_db)
):

    documento = datos.documento_paciente.strip()

    # Verificar fecha de vencimiento
    if datos.fecha_vencimiento < fecha_actual():

        raise HTTPException(
            status_code=400,
            detail="No se puede registrar un medicamento vencido"
        )

    # Consultar microservicio de pacientes
    verificar_paciente(documento)

    nuevo_medicamento = Medicamento(
        documento_paciente=documento,
        nombre=datos.nombre,
        dosis=datos.dosis,
        via_administracion=datos.via_administracion,
        frecuencia=datos.frecuencia,
        observaciones=datos.observaciones,
        fecha_vencimiento=datos.fecha_vencimiento,
        estado="Pendiente"
    )

    db.add(nuevo_medicamento)
    db.commit()
    db.refresh(nuevo_medicamento)

    return construir_respuesta(nuevo_medicamento)


# Buscar medicamento por identificador
@app.get(
    "/api/medicamentos/{id_medicamento}",
    response_model=MedicamentoResponse
)
def buscar_medicamento(
    id_medicamento: int,
    db: Session = Depends(get_db)
):

    medicamento = obtener_medicamento(
        id_medicamento,
        db
    )

    return construir_respuesta(medicamento)


# Actualizar medicamento
@app.put(
    "/api/medicamentos/{id_medicamento}",
    response_model=MedicamentoResponse
)
def actualizar_medicamento(
    id_medicamento: int,
    datos: MedicamentoUpdate,
    db: Session = Depends(get_db)
):

    medicamento = obtener_medicamento(
        id_medicamento,
        db,
        bloquear=True
    )

    if medicamento.estado != "Pendiente":

        raise HTTPException(
            status_code=409,
            detail="Solo se pueden actualizar medicamentos pendientes"
        )

    if datos.fecha_vencimiento < fecha_actual():

        raise HTTPException(
            status_code=400,
            detail="La fecha de vencimiento no puede estar vencida"
        )

    medicamento.nombre = datos.nombre
    medicamento.dosis = datos.dosis
    medicamento.frecuencia = datos.frecuencia
    medicamento.fecha_vencimiento = datos.fecha_vencimiento

    if "via_administracion" in datos.model_fields_set:

        medicamento.via_administracion = datos.via_administracion

    if "observaciones" in datos.model_fields_set:

        medicamento.observaciones = datos.observaciones

    db.commit()
    db.refresh(medicamento)

    return construir_respuesta(medicamento)


# Registrar administración del medicamento
@app.patch(
    "/api/medicamentos/{id_medicamento}/administrar",
    response_model=MedicamentoResponse
)
def administrar_medicamento(
    id_medicamento: int,
    db: Session = Depends(get_db)
):

    medicamento = obtener_medicamento(
        id_medicamento,
        db,
        bloquear=True
    )

    if medicamento.estado != "Pendiente":

        raise HTTPException(
            status_code=409,
            detail="El medicamento no está pendiente de administración"
        )

    # Verificar que el medicamento no esté vencido
    if medicamento.fecha_vencimiento < fecha_actual():

        raise HTTPException(
            status_code=409,
            detail="No se puede administrar un medicamento vencido"
        )

    # Verificar que el paciente continúe activo
    verificar_paciente(
        medicamento.documento_paciente
    )

    # Comprobar nuevamente la fecha antes del registro
    if medicamento.fecha_vencimiento < fecha_actual():

        raise HTTPException(
            status_code=409,
            detail="No se puede administrar un medicamento vencido"
        )

    medicamento.estado = "Administrado"

    medicamento.fecha_administracion = datetime.now(
        timezone.utc
    )

    db.commit()
    db.refresh(medicamento)

    return construir_respuesta(medicamento)


# Cancelar medicamento
@app.patch(
    "/api/medicamentos/{id_medicamento}/cancelar",
    response_model=MedicamentoResponse
)
def cancelar_medicamento(
    id_medicamento: int,
    db: Session = Depends(get_db)
):

    medicamento = obtener_medicamento(
        id_medicamento,
        db,
        bloquear=True
    )

    if medicamento.estado != "Pendiente":

        raise HTTPException(
            status_code=409,
            detail="Solo se pueden cancelar medicamentos pendientes"
        )

    medicamento.estado = "Cancelado"

    db.commit()
    db.refresh(medicamento)

    return construir_respuesta(medicamento)