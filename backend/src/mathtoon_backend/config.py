"""Load shared Python configuration without overriding injected settings."""

import os
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Settings:
    database_url: str
    auth_secret: str
    llm_budget_usd: Decimal = Decimal("20")
    token_minutes: int = 480
    # When both are set, server startup runs the demo seed (accounts and content files).
    seed_student_password: str = ""
    seed_admin_password: str = ""

    def __post_init__(self):
        if len(self.auth_secret) < 32 or self.auth_secret == "change-me":
            raise ValueError("Set AUTH_SECRET to a random string of at least 32 characters")
        if not self.llm_budget_usd.is_finite() or self.llm_budget_usd < 0:
            raise ValueError("LLM_BUDGET_USD must be a finite non-negative number")
        if self.token_minutes <= 0:
            raise ValueError("AUTH_TOKEN_MINUTES must be positive")

    @classmethod
    def from_env(cls):
        load_dotenv(ROOT / ".env")
        return cls(
            database_url=os.getenv("DATABASE_URL", f"sqlite:///{ROOT / 'mathtoon.db'}"),
            auth_secret=os.getenv("AUTH_SECRET", ""),
            llm_budget_usd=Decimal(os.getenv("LLM_BUDGET_USD", "20")),
            token_minutes=int(os.getenv("AUTH_TOKEN_MINUTES", "480")),
            seed_student_password=os.getenv("SEED_STUDENT_PASSWORD", ""),
            seed_admin_password=os.getenv("SEED_ADMIN_PASSWORD", ""),
        )
