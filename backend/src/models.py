from sqlalchemy import Float, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

class Base(DeclarativeBase):
    pass

class Student(Base):
    __tablename__ = "students"
    seating_no: Mapped[str] = mapped_column(String(32), primary_key=True)
    arabic_name: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_name: Mapped[str] = mapped_column(Text, nullable=False)
    total_degree: Mapped[float | None] = mapped_column(Float, nullable=True)
    percentage: Mapped[float | None] = mapped_column(Float, nullable=True)
    general_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    student_case_desc: Mapped[str] = mapped_column(String(120), nullable=False)
