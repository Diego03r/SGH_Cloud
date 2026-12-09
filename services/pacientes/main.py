from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from database import Base, engine, get_db
from models import Paciente
from schemas import (
    PacienteCreate,
    PacienteUpdate,
    PacienteResponse
)


# Crear las tablas al iniciar el microservicio
@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


# Configuración de la API
app = FastAPI(
    title="SGH - Microservicio de Pacientes",
    description="Gestión de pacientes del sistema de hospitalización",
    version="1.0.0",
    lifespan=lifespan
)


# Estado del microservicio
@app.get("/")
def inicio():
    return {
        "servicio": "Microservicio de Pacientes",
        "estado": "Funcionando",
        "version": "1.0.0"
    }


# Verificar conexión con PostgreSQL
@app.get("/health")
def health(db: Session = Depends(get_db)):

    try:
        db.execute(text("SELECT 1"))

        return {
            "servicio": "pacientes",
            "estado": "healthy",
            "base_datos": "PostgreSQL",
            "conexion": "Correcta"
        }

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Error de conexión con la base de datos"
        )


# Listar pacientes
@app.get(
    "/api/pacientes",
    response_model=list[PacienteResponse]
)
def listar_pacientes(db: Session = Depends(get_db)):

    return db.query(Paciente).order_by(
        Paciente.fecha_registro.desc()
    ).all()


# Buscar paciente por documento
@app.get(
    "/api/pacientes/{documento}",
    response_model=PacienteResponse
)
def buscar_paciente(
    documento: str,
    db: Session = Depends(get_db)
):

    paciente = db.query(Paciente).filter(
        Paciente.documento == documento
    ).first()

    if not paciente:
        raise HTTPException(
            status_code=404,
            detail="Paciente no encontrado"
        )

    return paciente


# Registrar paciente
@app.post(
    "/api/pacientes",
    response_model=PacienteResponse,
    status_code=201
)
def registrar_paciente(
    datos: PacienteCreate,
    db: Session = Depends(get_db)
):

    existente = db.query(Paciente).filter(
        Paciente.documento == datos.documento
    ).first()

    if existente:
        raise HTTPException(
            status_code=409,
            detail="El paciente ya está registrado"
        )

    paciente = Paciente(
        documento=datos.documento,
        nombre_completo=datos.nombre_completo,
        edad=datos.edad,
        activo=True
    )

    try:
        db.add(paciente)
        db.commit()
        db.refresh(paciente)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="No se pudo registrar el paciente"
        )

    return paciente


# Actualizar paciente
@app.put(
    "/api/pacientes/{documento}",
    response_model=PacienteResponse
)
def actualizar_paciente(
    documento: str,
    datos: PacienteUpdate,
    db: Session = Depends(get_db)
):

    paciente = db.query(Paciente).filter(
        Paciente.documento == documento
    ).first()

    if not paciente:
        raise HTTPException(
            status_code=404,
            detail="Paciente no encontrado"
        )

    paciente.nombre_completo = datos.nombre_completo
    paciente.edad = datos.edad

    db.commit()
    db.refresh(paciente)

    return paciente


# Inactivar paciente
@app.patch(
    "/api/pacientes/{documento}/inactivar",
    response_model=PacienteResponse
)
def inactivar_paciente(
    documento: str,
    db: Session = Depends(get_db)
):

    paciente = db.query(Paciente).filter(
        Paciente.documento == documento
    ).first()

    if not paciente:
        raise HTTPException(
            status_code=404,
            detail="Paciente no encontrado"
        )

    paciente.activo = False

    db.commit()
    db.refresh(paciente)

    return paciente


# Reactivar paciente
@app.patch(
    "/api/pacientes/{documento}/reactivar",
    response_model=PacienteResponse
)
def reactivar_paciente(
    documento: str,
    db: Session = Depends(get_db)
):

    paciente = db.query(Paciente).filter(
        Paciente.documento == documento
    ).first()

    if not paciente:
        raise HTTPException(
            status_code=404,
            detail="Paciente no encontrado"
        )

    paciente.activo = True

    db.commit()
    db.refresh(paciente)

    return paciente