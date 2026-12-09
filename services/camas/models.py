from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    CheckConstraint,
    func
)

from database import Base


class Cama(Base):

    __tablename__ = "camas"

    id_cama = Column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    numero_cama = Column(
        String(20),
        unique=True,
        nullable=False
    )

    habitacion = Column(
        String(50),
        nullable=False,
        default="Sin asignar"
    )

    area = Column(
        String(100),
        nullable=False,
        default="Sin asignar",
        server_default="Sin asignar"
    )

    estado = Column(
        String(30),
        nullable=False,
        default="Disponible"
    )

    fecha_registro = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "estado IN ('Disponible', 'Ocupada', "
            "'Limpieza', 'Mantenimiento')",
            name="ck_cama_estado"
        ),
    )