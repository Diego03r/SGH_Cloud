from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy import text, func
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from database import Base, engine, get_db
from models import Cama
from schemas import (
    CamaCreate,
    CamaUpdate,
    CamaEstado,
    CamaResponse,
    CamaResumen
)


CAPACIDAD_MAXIMA = 50


# Crear y actualizar las tablas al iniciar
@asynccontextmanager
async def lifespan(app: FastAPI):

    Base.metadata.create_all(bind=engine)

    with engine.begin() as conexion:

        # Agregar el área hospitalaria sin eliminar
        # las camas registradas anteriormente
        conexion.execute(
            text(
                """
                ALTER TABLE camas
                ADD COLUMN IF NOT EXISTS area
                VARCHAR(100)
                NOT NULL
                DEFAULT 'Sin asignar'
                """
            )
        )

        # Actualizar la restricción de estados
        # sin eliminar los registros existentes
        conexion.execute(
            text(
                """
                ALTER TABLE camas
                DROP CONSTRAINT IF EXISTS ck_cama_estado
                """
            )
        )

        conexion.execute(
            text(
                """
                ALTER TABLE camas
                ADD CONSTRAINT ck_cama_estado
                CHECK (
                    estado IN (
                        'Disponible',
                        'Ocupada',
                        'Limpieza',
                        'Mantenimiento'
                    )
                )
                """
            )
        )

    yield


app = FastAPI(
    title="SGH - Microservicio de Camas",
    description="Gestión de camas y capacidad hospitalaria",
    version="1.0.0",
    lifespan=lifespan
)


# Inicio del microservicio
@app.get("/")
def inicio():

    return {
        "servicio": "Microservicio de Camas",
        "estado": "Funcionando",
        "version": "1.0.0",
        "capacidad_maxima": CAPACIDAD_MAXIMA
    }


# Verificar conexión con PostgreSQL
@app.get("/health")
def health(db: Session = Depends(get_db)):

    try:

        db.execute(text("SELECT 1"))

        return {
            "servicio": "camas",
            "estado": "healthy",
            "base_datos": "PostgreSQL",
            "conexion": "Correcta"
        }

    except Exception:

        raise HTTPException(
            status_code=503,
            detail="Error de conexión con PostgreSQL"
        )


# Listar todas las camas
@app.get(
    "/api/camas",
    response_model=list[CamaResponse]
)
def listar_camas(db: Session = Depends(get_db)):

    return db.query(Cama).order_by(
        Cama.id_cama
    ).all()


# Resumen de capacidad hospitalaria
@app.get(
    "/api/camas/resumen",
    response_model=CamaResumen
)
def resumen_camas(db: Session = Depends(get_db)):

    resultados = dict(
        db.query(
            Cama.estado,
            func.count(Cama.id_cama)
        ).group_by(Cama.estado).all()
    )

    disponibles = resultados.get("Disponible", 0)
    ocupadas = resultados.get("Ocupada", 0)
    limpieza = resultados.get("Limpieza", 0)
    mantenimiento = resultados.get("Mantenimiento", 0)

    total = (
        disponibles
        + ocupadas
        + limpieza
        + mantenimiento
    )

    return {
        "capacidad_maxima": CAPACIDAD_MAXIMA,
        "total_camas": total,
        "disponibles": disponibles,
        "ocupadas": ocupadas,
        "limpieza": limpieza,
        "mantenimiento": mantenimiento,
        "cupos_restantes": max(
            0,
            CAPACIDAD_MAXIMA - total
        )
    }


# Registrar una cama
@app.post(
    "/api/camas",
    response_model=CamaResponse,
    status_code=201
)
def registrar_cama(
    datos: CamaCreate,
    db: Session = Depends(get_db)
):

    numero = datos.numero_cama.strip().upper()
    habitacion = datos.habitacion.strip() or "Sin asignar"
    area = datos.area.strip()

    if not numero or not area:

        raise HTTPException(
            status_code=400,
            detail="El número de cama y el área hospitalaria son obligatorios"
        )

    try:

        # Evitar superar las 50 camas
        # mediante registros simultáneos
        db.execute(
            text(
                "LOCK TABLE camas "
                "IN SHARE ROW EXCLUSIVE MODE"
            )
        )

        existente = db.query(Cama).filter(
            Cama.numero_cama == numero
        ).first()

        if existente:

            raise HTTPException(
                status_code=409,
                detail="El número de cama ya existe"
            )

        total = db.query(Cama).count()

        if total >= CAPACIDAD_MAXIMA:

            raise HTTPException(
                status_code=409,
                detail="Capacidad máxima de 50 camas alcanzada"
            )

        nueva_cama = Cama(
            numero_cama=numero,
            habitacion=habitacion,
            area=area,
            estado=datos.estado
        )

        db.add(nueva_cama)
        db.commit()
        db.refresh(nueva_cama)

        return nueva_cama

    except IntegrityError:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="No fue posible registrar la cama"
        )

    except Exception:

        db.rollback()
        raise


# Buscar una cama por identificador
@app.get(
    "/api/camas/{id_cama}",
    response_model=CamaResponse
)
def buscar_cama(
    id_cama: int,
    db: Session = Depends(get_db)
):

    cama = db.get(Cama, id_cama)

    if not cama:

        raise HTTPException(
            status_code=404,
            detail="Cama no encontrada"
        )

    return cama


# Actualizar información de una cama
@app.put(
    "/api/camas/{id_cama}",
    response_model=CamaResponse
)
def actualizar_cama(
    id_cama: int,
    datos: CamaUpdate,
    db: Session = Depends(get_db)
):

    cama = db.get(Cama, id_cama)

    if not cama:

        raise HTTPException(
            status_code=404,
            detail="Cama no encontrada"
        )

    numero = datos.numero_cama.strip().upper()
    habitacion = datos.habitacion.strip() or "Sin asignar"
    area = datos.area.strip()

    if not numero or not area:

        raise HTTPException(
            status_code=400,
            detail="El número de cama y el área hospitalaria son obligatorios"
        )

    existente = db.query(Cama).filter(
        Cama.numero_cama == numero,
        Cama.id_cama != id_cama
    ).first()

    if existente:

        raise HTTPException(
            status_code=409,
            detail="El número de cama ya existe"
        )

    cama.numero_cama = numero
    cama.habitacion = habitacion
    cama.area = area

    try:

        db.commit()
        db.refresh(cama)

        return cama

    except IntegrityError:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="No fue posible actualizar la cama"
        )


# Cambiar el estado de una cama
@app.patch(
    "/api/camas/{id_cama}/estado",
    response_model=CamaResponse
)
def cambiar_estado(
    id_cama: int,
    datos: CamaEstado,
    db: Session = Depends(get_db)
):

    cama = db.query(Cama).filter(
        Cama.id_cama == id_cama
    ).with_for_update().first()

    if not cama:

        raise HTTPException(
            status_code=404,
            detail="Cama no encontrada"
        )

    if (
        cama.estado == "Ocupada"
        and datos.estado == "Mantenimiento"
    ):

        raise HTTPException(
            status_code=409,
            detail="Una cama ocupada no puede pasar a mantenimiento"
        )

    if (
        cama.estado == "Mantenimiento"
        and datos.estado == "Ocupada"
    ):

        raise HTTPException(
            status_code=409,
            detail="Una cama en mantenimiento no puede ser ocupada"
        )

    # Evitar que una cama en limpieza
    # pase directamente a mantenimiento
    if (
        cama.estado == "Limpieza"
        and datos.estado == "Mantenimiento"
    ):

        raise HTTPException(
            status_code=409,
            detail="Primero debe finalizar la limpieza de la cama"
        )

    # Actualizar el estado hospitalario
    cama.estado = datos.estado

    try:

        db.commit()
        db.refresh(cama)

        return cama

    except IntegrityError:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="No fue posible actualizar el estado de la cama"
        )

    except Exception:

        db.rollback()
        raise