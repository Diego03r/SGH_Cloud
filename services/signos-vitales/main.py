import os
from contextlib import asynccontextmanager

import jwt
from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from database import Base, engine, get_db
from models import SignoVital
from schemas import SignoVitalCreate, SignoVitalResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="SGH - Microservicio de Signos Vitales",
    description="Gestión de signos vitales de pacientes",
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
                "require": ["sub", "exp", "iss", "aud"]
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
            detail="No tienes permisos para acceder a signos vitales"
        )


# Estado del microservicio
@app.get("/")
def inicio():
    return {
        "servicio": "Microservicio de Signos Vitales",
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
            "servicio": "signos-vitales",
            "estado": "healthy",
            "base_datos": "PostgreSQL",
            "conexion": "Correcta"
        }

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Error de conexión con la base de datos"
        )


# Listar signos vitales
@app.get(
    "/api/signos-vitales",
    response_model=list[SignoVitalResponse]
)
@app.get(
    "/v1/signos-vitales",
    response_model=list[SignoVitalResponse]
)
def listar_signos_vitales(
    db: Session = Depends(get_db),
    usuario: dict = Depends(obtener_usuario)
):
    verificar_permisos(usuario)

    return db.query(SignoVital).order_by(
        SignoVital.fecha_registro.desc()
    ).all()


# Consultar signos vitales por documento
@app.get(
    "/api/signos-vitales/{documento}",
    response_model=list[SignoVitalResponse]
)
@app.get(
    "/v1/signos-vitales/{documento}",
    response_model=list[SignoVitalResponse]
)
def buscar_signos_vitales(
    documento: str,
    db: Session = Depends(get_db),
    usuario: dict = Depends(obtener_usuario)
):
    verificar_permisos(usuario)

    return db.query(SignoVital).filter(
        SignoVital.documento_paciente == documento
    ).order_by(
        SignoVital.fecha_registro.desc()
    ).all()


# Registrar signos vitales
@app.post(
    "/api/signos-vitales",
    response_model=SignoVitalResponse,
    status_code=201
)
@app.post(
    "/v1/signos-vitales",
    response_model=SignoVitalResponse,
    status_code=201
)
def registrar_signos_vitales(
    datos: SignoVitalCreate,
    db: Session = Depends(get_db),
    usuario: dict = Depends(obtener_usuario)
):
    verificar_permisos(usuario)

    registro = SignoVital(
        documento_paciente=datos.documento_paciente,
        temperatura=datos.temperatura,
        frecuencia_cardiaca=datos.frecuencia_cardiaca,
        frecuencia_respiratoria=datos.frecuencia_respiratoria,
        presion_sistolica=datos.presion_sistolica,
        presion_diastolica=datos.presion_diastolica,
        saturacion_oxigeno=datos.saturacion_oxigeno,
        observaciones=datos.observaciones,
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
            detail="No se pudieron registrar los signos vitales"
        )

    return registro