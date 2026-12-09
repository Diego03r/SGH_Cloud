from datetime import datetime

from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    model_validator
)


class SignoVitalBase(BaseModel):
    documento_paciente: str = Field(
        min_length=1, max_length=30
    )

    temperatura: float = Field(
        ge=20, le=50
    )

    frecuencia_cardiaca: int = Field(
        ge=0, le=300
    )

    frecuencia_respiratoria: int = Field(
        ge=0, le=100
    )

    presion_sistolica: int = Field(
        ge=0, le=300
    )

    presion_diastolica: int = Field(
        ge=0, le=200
    )

    saturacion_oxigeno: float = Field(
        ge=0, le=100
    )

    observaciones: str = Field(
        default="", max_length=2000
    )

    @model_validator(mode="after")
    def validar_presion_arterial(self):
        if self.presion_diastolica > self.presion_sistolica:
            raise ValueError(
                "La presión diastólica no puede ser "
                "mayor que la presión sistólica."
            )

        return self


class SignoVitalCreate(SignoVitalBase):
    pass


class SignoVitalResponse(SignoVitalBase):
    id: int
    registrado_por: str
    fecha_registro: datetime

    model_config = ConfigDict(from_attributes=True)