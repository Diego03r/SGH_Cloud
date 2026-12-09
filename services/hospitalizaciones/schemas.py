from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, ConfigDict


# Estados de hospitalización
EstadoHospitalizacion = Literal[
    "Activa",
    "Finalizada"
]


# Datos básicos de hospitalización
class HospitalizacionBase(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True
    )

    diagnostico: str = Field(
        min_length=1,
        max_length=2000
    )

    observaciones: str | None = Field(
        default=None,
        max_length=3000
    )


# Registrar hospitalización
class HospitalizacionCreate(HospitalizacionBase):

    documento_paciente: str = Field(
        min_length=1,
        max_length=30
    )

    id_cama: int = Field(
        gt=0
    )


# Actualizar hospitalización
class HospitalizacionUpdate(HospitalizacionBase):
    pass


# Registrar alta médica
class HospitalizacionAlta(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True
    )

    motivo_alta: str = Field(
        min_length=1,
        max_length=2000
    )


# Respuesta de la API
class HospitalizacionResponse(HospitalizacionBase):

    id_hospitalizacion: int
    documento_paciente: str
    id_cama: int
    fecha_ingreso: datetime
    fecha_alta: datetime | None = None
    motivo_alta: str | None = None
    estado: EstadoHospitalizacion

    model_config = ConfigDict(
        from_attributes=True
    )


# Resumen general de hospitalizaciones
class HospitalizacionResumen(BaseModel):

    total_hospitalizaciones: int
    activas: int
    finalizadas: int