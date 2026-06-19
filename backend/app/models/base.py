"""SQLAlchemy declarative base + shared column defaults."""
from uuid import uuid4

from sqlalchemy.orm import DeclarativeBase


def generate_uuid() -> str:
    """Generate a new UUID4 string for use as default values."""
    return str(uuid4())


class Base(DeclarativeBase):
    pass
