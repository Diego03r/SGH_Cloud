from datetime import datetime, timezone

from sqlalchemy import String, Integer, Float, Text, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class SignoVital(Base):
    __tablename__ = "signos_vitales"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )

    documento_paciente: Mapped[str] = mapped_column(
        String(30), nullable=False, index=True
    )

    temperatura: Mapped[float] = mapped_column(
        Float, nullable=False
    )

    frecuencia_cardiaca: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    frecuencia_respiratoria: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    presion_sistolica: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    presion_diastolica: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    saturacion_oxigeno: Mapped[float] = mapped_column(
        Float, nullable=False
    )

    observaciones: Mapped[str] = mapped_column(
        Text, default=""
    )

    registrado_por: Mapped[str] = mapped_column(
        String(100), nullable=False
    )

    fecha_registro: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )