"""Domain types for Ogero API responses."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Self, TypedDict

from pydantic import BaseModel

type Content = bytes | str


@dataclass(slots=True)
class Account:
    """Phone and internet account identifiers."""

    phone: str = ""
    internet: str = ""

    def __str__(self) -> str:
        return f"Internet# {self.internet} | Phone# {self.phone}"

    def __repr__(self) -> str:
        return self.__str__()


class BillStatus(Enum):
    """Bill payment status."""

    UNKNOWN = 0
    PAID = 1
    UNPAID = 2


@dataclass(slots=True)
class BillAmount:
    """Monetary amount with currency."""

    amount: float = 0
    currency: str = "LBP"

    def __post_init__(self) -> None:
        if self.currency in ("L.L.", "LL", "L.L"):
            self.currency = "LBP"

    @classmethod
    def parse(cls, str_val: str) -> Self:
        """Parse a string like ``1,234 L.L.`` into a BillAmount."""
        amount_str, currency = str_val.split(" ", 1)
        amount = float(amount_str.replace(",", ""))
        return cls(amount=amount, currency=currency)

    def __str__(self) -> str:
        return f"{self.amount!s} {self.currency}"

    def __repr__(self) -> str:
        return self.__str__()


@dataclass(slots=True)
class Bill:
    """A single bill row."""

    date: datetime
    amount: BillAmount
    status: BillStatus = BillStatus.UNKNOWN

    def __str__(self) -> str:
        if self.status == BillStatus.PAID:
            status = "paid"
        elif self.status == BillStatus.UNPAID:
            status = "not paid"
        else:
            status = "unknown"

        return f"Bill [{self.date.strftime('%b %Y')}], {self.amount}: {status}"

    def __repr__(self) -> str:
        return self.__str__()


@dataclass(slots=True)
class BillInfo:
    """Outstanding balance and bill history."""

    total_outstanding: BillAmount
    bills: list[Bill] = field(default_factory=list)

    def __str__(self) -> str:
        return f"Total outstanding: {self.total_outstanding}"

    def __repr__(self) -> str:
        return self.__str__()


@dataclass(slots=True)
class ConsumptionInfo:
    """Internet consumption snapshot."""

    speed: str = ""
    quota: float = 0
    total_consumption: float = 0
    extra_consumption: float = 0
    last_update: datetime | None = None

    def __str__(self) -> str:
        return (
            f"Total Consumption: {self.total_consumption} GB; "
            f"Last update: {self.last_update}"
        )

    def __repr__(self) -> str:
        return self.__str__()


class ErrorResponseContent(TypedDict):
    code: int | str
    message: str


class ErrorResponse(TypedDict):
    error: ErrorResponseContent


class LoginResponse(TypedDict):
    SessionID: str


class ConfigUser(BaseModel):
    username: str
    password: str


class OgeroConfigFile(BaseModel):
    """Config file definition for integration tests."""

    users: list[ConfigUser] | None = None
