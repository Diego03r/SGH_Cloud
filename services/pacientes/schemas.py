from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


# Datos básicos del paciente
class PacienteBase(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True
    )

    nombre_completo: str = Field(
        min_length=1,
        max_length=120
    )

    edad: int = Field(
        ge=0,
        le=130
    )


# Registrar un paciente
class PacienteCreate(PacienteBase):

    documento: str = Field(
        min_length=1,
        max_length=30
    )


# Actualizar un paciente
class PacienteUpdate(PacienteBase):
    pass


# Respuesta de la API
class PacienteResponse(PacienteBase):

    documento: str
    activo: bool
    fecha_registro: datetime

    model_config = ConfigDict(
        from_attributes=True
    )