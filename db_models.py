from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class Job(Base):
    """Модель задания, сохранённого в базе данных."""

    __tablename__ = "jobs"

    # Идентификатор задания, полученный от Slurm.
    job_id: Mapped[str] = mapped_column(String(32), primary_key=True)

    # Имя задания в Slurm.
    job_name: Mapped[str] = mapped_column(String(100), nullable=False)

    # Путь к рабочей директории задания на Slurm-хосте.
    work_dir: Mapped[str] = mapped_column(String(1024), nullable=False)