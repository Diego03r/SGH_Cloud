from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    Date,
    DateTime,
    CheckConstraint,
    func
)

from database import Base


class Medicamento(Base):

    __tablename__ = "medicamentos"

    id_medicamento = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    documento_paciente = Column(
        String(30),
        nullable=False,
        index=True
    )

    nombre = Column(
        String(150),
        nullable=False
    )

    dosis = Column(
        String(100),
        nullable=False
    )

    via_administracion = Column(
        String(100),
        nullable=False,
        default="Sin registrar",
        server_default="Sin registrar"
    )

    frecuencia = Column(
        String(100),
        nullable=False
    )

    observaciones = Column(
        Text,
        nullable=False,
        default="",
        server_default=""
    )

    fecha_vencimiento = Column(
        Date,
        nullable=False
    )

    fecha_registro = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    fecha_administracion = Column(
        DateTime(timezone=True),
        nullable=True
    )

    estado = Column(
        String(30),
        nullable=False,
        default="Pendiente"
    )

    __table_args__ = (
        CheckConstraint(
            "estado IN ('Pendiente', 'Administrado', 'Cancelado')",
            name="ck_medicamento_estado"
        ),
        CheckConstraint(
            "(estado = 'Administrado' AND fecha_administracion IS NOT NULL) "
            "OR (estado != 'Administrado' AND fecha_administracion IS NULL)",
            name="ck_medicamento_administracion"
        ),
    )