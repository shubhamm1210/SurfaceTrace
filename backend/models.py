from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    synthetic: Mapped[bool]


class Organisation(Base):
    __tablename__ = "organisation"
    name: Mapped[str] = mapped_column(String(120), unique=True)


class Asset(Base):
    __tablename__ = "asset"
    hostname: Mapped[str] = mapped_column(String(253), unique=True)
    owner_id: Mapped[UUID | None] = mapped_column(ForeignKey("organisation.id"), index=True)
    owner: Mapped[Organisation | None] = relationship()
    environment: Mapped[str] = mapped_column(String(32))
    tracked: Mapped[bool]


class Dependency(Base):
    __tablename__ = "dependency"
    __table_args__ = (UniqueConstraint("consumer_id", "provider_id"),
                      CheckConstraint("consumer_id <> provider_id"))
    consumer_id: Mapped[UUID] = mapped_column(ForeignKey("asset.id"))
    provider_id: Mapped[UUID] = mapped_column(ForeignKey("asset.id"), index=True)


class AuthorisedScope(Base):
    __tablename__ = "authorised_scope"
    __table_args__ = (UniqueConstraint("organisation_id", "asset_id"),
                      CheckConstraint("expires_at > starts_at"))
    organisation_id: Mapped[UUID] = mapped_column(ForeignKey("organisation.id"))
    asset_id: Mapped[UUID] = mapped_column(ForeignKey("asset.id"), index=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked: Mapped[bool] = mapped_column(default=True)


class Evidence(Base):
    __tablename__ = "evidence"
    __table_args__ = (UniqueConstraint("source", "provenance"),)
    asset_id: Mapped[UUID] = mapped_column(ForeignKey("asset.id"), index=True)
    asset: Mapped[Asset] = relationship()
    evidence_type: Mapped[str] = mapped_column(String(64))
    source: Mapped[str] = mapped_column(String(64))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    provenance: Mapped[str] = mapped_column(String(160))
    observation: Mapped[dict] = mapped_column(JSONB)


class ScanRun(Base):
    __tablename__ = "scan_run"
    __table_args__ = (CheckConstraint("status IN ('planned','denied','completed','failed')"),)
    scope_id: Mapped[UUID] = mapped_column(ForeignKey("authorised_scope.id"), index=True)
    scope: Mapped[AuthorisedScope] = relationship()
    status: Mapped[str]


class Finding(Base):
    __tablename__ = "finding"
    evidence_id: Mapped[UUID] = mapped_column(ForeignKey("evidence.id"), index=True)
    evidence: Mapped[Evidence] = relationship()
    scan_run_id: Mapped[UUID | None] = mapped_column(ForeignKey("scan_run.id"), index=True)
    summary: Mapped[str] = mapped_column(String(500))
    verified: Mapped[bool] = mapped_column(default=False)


class DiscoveryRun(Base):
    __tablename__ = "discovery_run"
    __table_args__ = (CheckConstraint("status IN ('running','completed','partial','failed')"),)
    status: Mapped[str]
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    processed: Mapped[int] = mapped_column(default=0)
    new_assets: Mapped[int] = mapped_column(default=0)
    new_evidence: Mapped[int] = mapped_column(default=0)
    duplicates: Mapped[int] = mapped_column(default=0)
    errors: Mapped[list] = mapped_column(JSONB, default=list)
    evidence_ids: Mapped[list] = mapped_column(JSONB, default=list)


class InventoryRun(Base):
    __tablename__ = "inventory_run"
    processed: Mapped[int]
    added: Mapped[int]
    duplicates: Mapped[int]
    errors: Mapped[list] = mapped_column(JSONB)
    status: Mapped[str]


class EnvironmentResult(Base):
    __tablename__ = "environment_result"
    asset_id: Mapped[UUID] = mapped_column(ForeignKey("asset.id"), unique=True)
    decision: Mapped[dict] = mapped_column(JSONB)


class Website(Base):
    __tablename__ = "website"
    __table_args__ = (UniqueConstraint("asset_id", "name"),)
    asset_id: Mapped[UUID] = mapped_column(ForeignKey("asset.id"))
    name: Mapped[str]
    details: Mapped[dict] = mapped_column(JSONB)


class ServiceAPI(Base):
    __tablename__ = "service_api"
    __table_args__ = (UniqueConstraint("asset_id", "protocol", "base_path", "name"),)
    asset_id: Mapped[UUID] = mapped_column(ForeignKey("asset.id"))
    name: Mapped[str]
    protocol: Mapped[str]
    base_path: Mapped[str]


class ApiOperation(Base):
    __tablename__ = "api_operation"
    __table_args__ = (UniqueConstraint("api_id", "operation"),)
    api_id: Mapped[UUID] = mapped_column(ForeignKey("service_api.id"))
    operation: Mapped[str]
    comparison: Mapped[dict] = mapped_column(JSONB)
