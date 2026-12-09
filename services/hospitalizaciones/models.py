from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    CheckConstraint,
    Index,
    func,
    text
)

from database import Base


class Hospitalizacion(Base):

    __tablename__ = "hospitalizaciones"

    id_hospitalizacion = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    documento_paciente = Column(
        String(30),
        nullable=False,
        index=True
    )

    id_cama = Column(
        Integer,
        nullable=False,
        index=True
    )

    diagnostico = Column(
        Text,
        nullable=False
    )

    observaciones = Column(
        Text,
        nullable=True
    )

    fecha_ingreso = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    fecha_alta = Column(
        DateTime(timezone=True),
        nullable=True
    )

    motivo_alta = Column(
        Text,
        nullable=True
    )

    estado = Column(
        String(30),
        nullable=False,
        default="Activa"
    )

    __table_args__ = (

        CheckConstraint(
            "estado IN ('Activa', 'Finalizada')",
            name="ck_hospitalizacion_estado"
        ),

        CheckConstraint(
            "(estado = 'Activa' AND fecha_alta IS NULL) "
            "OR (estado = 'Finalizada' AND fecha_alta IS NOT NULL)",
            name="ck_hospitalizacion_alta"
        ),

        CheckConstraint(
            "fecha_alta IS NULL OR fecha_alta >= fecha_ingreso",
            name="ck_hospitalizacion_fechas"
        ),

        Index(
            "uq_hospitalizacion_paciente_activo",
            "documento_paciente",
            unique=True,
            postgresql_where=text("estado = 'Activa'")
        ),

        Index(
            "uq_hospitalizacion_cama_activa",
            "id_cama",
            unique=True,
            postgresql_where=text("estado = 'Activa'")
        ),

    )