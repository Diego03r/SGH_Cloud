import os
from contextlib import asynccontextmanager

import jwt

from fastapi import (
    FastAPI,
    Depends,
    HTTPException
)

from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)

from sqlalchemy.orm import Session
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from database import Base, engine, get_db
from models import Triage
from schemas import TriageCreate, TriageResponse


# Crear y actualizar las tablas
@asynccontextmanager
async def lifespan(app: FastAPI):

    Base.metadata.create_all(bind=engine)

    # Agregar los signos vitales sin eliminar
    # los registros de triage existentes
    with engine.begin() as conexion:

        conexion.execute(
            text(
                """
                ALTER TABLE triages
                ADD COLUMN IF NOT EXISTS temperatura
                DOUBLE PRECISION
                """
            )
        )

        conexion.execute(
            text(
                """
                ALTER TABLE triages
                ADD COLUMN IF NOT EXISTS frecuencia_cardiaca
                INTEGER
                """
            )
        )

        conexion.execute(
            text(
                """
                ALTER TABLE triages
                ADD COLUMN IF NOT EXISTS saturacion_oxigeno
                DOUBLE PRECISION
                """
            )
        )

    yield


app = FastAPI(
    title="SGH - Microservicio de Triage",
    description="Gestión de triage hospitalario",
    version="1.0.0",
    lifespan=lifespan
)


security = HTTPBearer()


# Validar token JWT
def obtener_usuario(
    credenciales: HTTPAuthorizationCredentials = Depends(security)
):

    try:

        ruta_clave = os.getenv(
            "JWT_PUBLIC_KEY_PATH",
            "/keys/public.pem"
        )

        with open(ruta_clave, "r") as archivo:

            clave_publica = archivo.read()

        payload = jwt.decode(
            credenciales.credentials,
            clave_publica,
            algorithms=["RS256"],
            audience=os.environ["JWT_AUDIENCE"],
            issuer=os.environ["JWT_ISSUER"],
            options={
                "require": [
                    "sub",
                    "exp",
                    "iss",
                    "aud"
                ]
            }
        )

        return payload

    except jwt.InvalidTokenError:

        raise HTTPException(
            status_code=401,
            detail="Token inválido o expirado"
        )

    except (OSError, KeyError):

        raise HTTPException(
            status_code=503,
            detail="Servicio de autenticación no disponible"
        )


# Validar permisos
def verificar_permisos(usuario: dict):

    if usuario.get("rol") not in [
        "Administrador",
        "Médico",
        "Enfermería"
    ]:

        raise HTTPException(
            status_code=403,
            detail="No tienes permisos para acceder a triage"
        )


# Estado del microservicio
@app.get("/")
def inicio():

    return {
        "servicio": "Microservicio de Triage",
        "estado": "Funcionando",
        "version": "1.0.0"
    }


# Verificar conexión con PostgreSQL
@app.get("/health")
@app.get("/health/ready")
def health(
    db: Session = Depends(get_db)
):

    try:

        db.execute(
            text("SELECT 1")
        )

        return {
            "servicio": "triage",
            "estado": "healthy",
            "base_datos": "PostgreSQL",
            "conexion": "Correcta"
        }

    except Exception:

        raise HTTPException(
            status_code=503,
            detail="Error de conexión con la base de datos"
        )


# Listar registros de triage
@app.get(
    "/api/triage",
    response_model=list[TriageResponse]
)
@app.get(
    "/v1/triage",
    response_model=list[TriageResponse]
)
def listar_triage(
    db: Session = Depends(get_db),
    usuario: dict = Depends(obtener_usuario)
):

    verificar_permisos(usuario)

    return db.query(Triage).order_by(
        Triage.fecha_registro.desc()
    ).all()


# Consultar triage por documento
@app.get(
    "/api/triage/{documento}",
    response_model=list[TriageResponse]
)
@app.get(
    "/v1/triage/{documento}",
    response_model=list[TriageResponse]
)
def buscar_triage(
    documento: str,
    db: Session = Depends(get_db),
    usuario: dict = Depends(obtener_usuario)
):

    verificar_permisos(usuario)

    return db.query(Triage).filter(
        Triage.documento_paciente == documento
    ).order_by(
        Triage.fecha_registro.desc()
    ).all()


# Registrar triage
@app.post(
    "/api/triage",
    response_model=TriageResponse,
    status_code=201
)
@app.post(
    "/v1/triage",
    response_model=TriageResponse,
    status_code=201
)
def registrar_triage(
    datos: TriageCreate,
    db: Session = Depends(get_db),
    usuario: dict = Depends(obtener_usuario)
):

    verificar_permisos(usuario)

    documento = datos.documento_paciente.strip()
    motivo = datos.motivo_consulta.strip()

    if not documento or len(motivo) < 3:

        raise HTTPException(
            status_code=400,
            detail="Verifica el documento y el motivo de consulta"
        )

    registro = Triage(
        documento_paciente=documento,
        motivo_consulta=motivo,
        nivel=datos.nivel,
        temperatura=datos.temperatura,
        frecuencia_cardiaca=datos.frecuencia_cardiaca,
        saturacion_oxigeno=datos.saturacion_oxigeno,
        observaciones=datos.observaciones.strip(),
        registrado_por=usuario["sub"]
    )

    try:

        db.add(registro)
        db.commit()
        db.refresh(registro)

    except SQLAlchemyError:

        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="No se pudo registrar el triage"
        )

    return registro