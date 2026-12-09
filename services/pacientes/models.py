from sqlalchemy import (
    Column,
    String,
    Integer,
    Boolean,
    DateTime,
    CheckConstraint,
    func
)

from database import Base


class Paciente(Base):

    __tablename__ = "pacientes"

    documento = Column(
        String(30),
        primary_key=True,
        index=True
    )

    nombre_completo = Column(
        String(120),
        nullable=False
    )

    edad = Column(
        Integer,
        nullable=False
    )

    activo = Column(
        Boolean,
        nullable=False,
        default=True
    )

    fecha_registro = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "edad >= 0 AND edad <= 130",
            name="ck_paciente_edad"
        ),
    )