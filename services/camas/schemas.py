from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, ConfigDict


# Estados permitidos para las camas
EstadoCama = Literal[
    "Disponible",
    "Ocupada",
    "Limpieza",
    "Mantenimiento"
]


# Datos básicos de una cama
class CamaBase(BaseModel):

    numero_cama: str = Field(
        min_length=1,
        max_length=20
    )

    habitacion: str = Field(
        default="Sin asignar",
        min_length=1,
        max_length=50
    )

    area: str = Field(
        min_length=1,
        max_length=100
    )


# Registrar una cama
class CamaCreate(CamaBase):

    estado: Literal[
        "Disponible",
        "Mantenimiento"
    ] = "Disponible"


# Actualizar una cama
class CamaUpdate(CamaBase):
    pass


# Cambiar el estado de una cama
class CamaEstado(BaseModel):

    estado: EstadoCama


# Respuesta de la API
class CamaResponse(CamaBase):

    id_cama: int
    estado: EstadoCama
    fecha_registro: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


# Resumen de capacidad hospitalaria
class CamaResumen(BaseModel):

    capacidad_maxima: int
    total_camas: int
    disponibles: int
    ocupadas: int
    limpieza: int
    mantenimiento: int
    cupos_restantes: int