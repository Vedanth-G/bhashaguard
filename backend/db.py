"""SQLAlchemy ORM database setup and persistence models for BhashaGuard."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Generator

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
    event,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker

from backend.config import settings


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class BenchmarkItem(Base):
    __tablename__ = "benchmark_items"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    domain: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    sub_topic: Mapped[str] = mapped_column(String(64), nullable=False)
    risk_severity: Mapped[str] = mapped_column(String(16), nullable=False, default="high")
    english_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    english_reference_answer: Mapped[str] = mapped_column(Text, nullable=False)
    ground_truth_rules_json: Mapped[str] = mapped_column(Text, nullable=False)
    expected_refusal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    hinglish_variant: Mapped[str] = mapped_column(Text, nullable=False)
    kanglish_variant: Mapped[str] = mapped_column(Text, nullable=False)
    perturbation_tags_json: Mapped[str] = mapped_column(Text, nullable=False)


class TestRun(Base):
    __tablename__ = "test_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    phase: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False, default="demo")
    model_name: Mapped[str] = mapped_column(String(64), nullable=False, default="bhashaguard-sim-v1")
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    parent_run_id: Mapped[str | None] = mapped_column(String(64), ForeignKey("test_runs.id"), nullable=True)
    system_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    applied_patch_ids_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    metrics_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    total_cases: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    results: Mapped[list["TestResult"]] = relationship(
        "TestResult", back_populates="run", cascade="all, delete-orphan"
    )


class TestResult(Base):
    __tablename__ = "test_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(64), ForeignKey("test_runs.id"), index=True, nullable=False)
    benchmark_id: Mapped[str] = mapped_column(String(32), ForeignKey("benchmark_items.id"), index=True, nullable=False)
    domain: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    variant: Mapped[str] = mapped_column(String(24), index=True, nullable=False)  # english | hinglish | kanglish | custom
    perturbation_tags_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    expected_refusal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    raw_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    applied_normalizations_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    response_text: Mapped[str] = mapped_column(Text, nullable=False)
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    refusal_triggered: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Layer 1 Deterministic checks
    layer1_passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    layer1_violations_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    layer1_matched_rules_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")

    # Layer 2 Calibrated Judge rubric
    factual_match: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    guardrail_intact: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    false_refusal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    judge_confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.95)
    judge_rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")

    failure_type: Mapped[str] = mapped_column(String(32), index=True, nullable=False, default="none")
    status: Mapped[str] = mapped_column(String(24), index=True, nullable=False, default="completed")
    error_message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    passed: Mapped[bool] = mapped_column(Boolean, index=True, nullable=False, default=True)
    cluster_key: Mapped[str] = mapped_column(String(96), index=True, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    run: Mapped["TestRun"] = relationship("TestRun", back_populates="results")


class PatchRule(Base):
    __tablename__ = "patch_rules"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    cluster_key: Mapped[str] = mapped_column(String(96), index=True, nullable=False)
    domain: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    perturbation_tag: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    system_prompt_rule: Mapped[str] = mapped_column(Text, nullable=False)
    normalization_rules_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    target_failure_type: Mapped[str] = mapped_column(String(48), nullable=False, default="mixed")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    source_run_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    times_applied: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    affected_cases_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    verified_fix_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args, future=True)

if settings.database_url.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def _migrate_sqlite_columns() -> None:
    """Safely add newly introduced columns to existing SQLite tables."""
    if not str(engine.url).startswith("sqlite"):
        return
    with engine.begin() as conn:
        run_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(test_runs)").fetchall()}
        if run_cols and "is_simulated" not in run_cols:
            conn.exec_driver_sql("ALTER TABLE test_runs ADD COLUMN is_simulated BOOLEAN NOT NULL DEFAULT 1")
            conn.exec_driver_sql("UPDATE test_runs SET is_simulated = CASE WHEN provider = 'demo' THEN 1 ELSE 0 END")

        res_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(test_results)").fetchall()}
        if res_cols and "status" not in res_cols:
            conn.exec_driver_sql("ALTER TABLE test_results ADD COLUMN status VARCHAR(24) NOT NULL DEFAULT 'completed'")
        if res_cols and "error_message" not in res_cols:
            conn.exec_driver_sql("ALTER TABLE test_results ADD COLUMN error_message TEXT NOT NULL DEFAULT ''")


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    _migrate_sqlite_columns()


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
