from datetime import datetime

from pydantic import BaseModel, Field, ConfigDict


class TriageBase(BaseModel):

    documento_paciente: str = Field(
        min_length=1,
        max_length=30
    )

    motivo_consulta: str = Field(
        min_length=3,
        max_length=1000
    )

    nivel: int = Field(
        ge=1,
        le=5
    )

    temperatura: float | None = Field(
        default=None,
        ge=20,
        le=50
    )

    frecuencia_cardiaca: int | None = Field(
        default=None,
        ge=0,
        le=350
    )

    saturacion_oxigeno: float | None = Field(
        default=None,
        ge=0,
        le=100
    )

    observaciones: str = Field(
        default="",
        max_length=2000
    )


class TriageCreate(TriageBase):
    pass


class TriageResponse(TriageBase):

    id: int
    registrado_por: str
    fecha_registro: datetime

    model_config = ConfigDict(
        from_attributes=True
    )