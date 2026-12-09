from datetime import datetime, timezone

from sqlalchemy import (
    String,
    Integer,
    Float,
    Text,
    DateTime
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column
)

from database import Base


class Triage(Base):

    __tablename__ = "triages"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    documento_paciente: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        index=True
    )

    motivo_consulta: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    nivel: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    temperatura: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    frecuencia_cardiaca: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    saturacion_oxigeno: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    observaciones: Mapped[str] = mapped_column(
        Text,
        default=""
    )

    registrado_por: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    fecha_registro: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )