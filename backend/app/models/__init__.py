from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


from app.models.trade import Importer, RiskScore, TradeDeclaration  # noqa: E402, F401
