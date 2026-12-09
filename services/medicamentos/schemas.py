from datetime import date, datetime
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    AliasChoices
)


# Estados de administración
EstadoMedicamento = Literal[
    "Pendiente",
    "Administrado",
    "Cancelado"
]


# Estados de vencimiento
EstadoVencimiento = Literal[
    "Vigente",
    "Próximo a vencer",
    "Vencido"
]


# Datos básicos del medicamento
class MedicamentoBase(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        populate_by_name=True
    )

    nombre: str = Field(
        min_length=1,
        max_length=150
    )

    dosis: str = Field(
        min_length=1,
        max_length=100
    )

    via_administracion: str = Field(
        default="Sin registrar",
        min_length=1,
        max_length=100,
        validation_alias=AliasChoices(
            "via_administracion",
            "viaAdministracion",
            "via"
        )
    )

    frecuencia: str = Field(
        min_length=1,
        max_length=100
    )

    observaciones: str = Field(
        default="",
        max_length=2000
    )

    fecha_vencimiento: date


# Registrar un medicamento
class MedicamentoCreate(MedicamentoBase):

    documento_paciente: str = Field(
        min_length=1,
        max_length=30
    )


# Actualizar un medicamento
class MedicamentoUpdate(MedicamentoBase):
    pass


# Respuesta de la API
class MedicamentoResponse(MedicamentoBase):

    id_medicamento: int
    documento_paciente: str
    fecha_registro: datetime
    fecha_administracion: datetime | None = None
    estado: EstadoMedicamento
    estado_vencimiento: EstadoVencimiento
    dias_para_vencer: int

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True
    )


# Alertas de vencimiento
class MedicamentoAlerta(BaseModel):

    id_medicamento: int
    documento_paciente: str
    nombre: str
    fecha_vencimiento: date
    dias_para_vencer: int
    estado_vencimiento: EstadoVencimiento
    mensaje: str


# Resumen de medicamentos
class MedicamentoResumen(BaseModel):

    total_medicamentos: int
    pendientes: int
    administrados: int
    cancelados: int
    vigentes: int
    proximos_a_vencer: int
    vencidos: int