import json
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from db import engine
from models import Asset, Dependency, Evidence, Organisation

path = Path(__file__).resolve().parents[1] / "datasets/synthetic/bank.json"
fixtures = {row["hostname"]: row for row in json.loads(path.read_text())}
if any(not host.endswith(".example") or row["synthetic"] is not True
       for host, row in fixtures.items()):
    raise ValueError("Expected synthetic fixture")


def ingest(db, asset):
    row = fixtures[asset.hostname]
    stmt = insert(Evidence).values(
        asset_id=asset.id, synthetic=True, source="phase0",
        provenance="bank.json:v1:" + asset.hostname, evidence_type="inventory",
        observed_at=datetime.fromisoformat("2026-01-01T00:00:00Z"),
        observation=row,
    ).on_conflict_do_nothing()
    db.execute(stmt)
    return db.scalars(select(Evidence).filter_by(
        source="phase0", provenance="bank.json:v1:" + asset.hostname,
        asset_id=asset.id, synthetic=True)).one()


def seed(db):
    assets = {}
    for host, row in fixtures.items():
        owner = row["owner"]
        owner_id = None
        if owner:
            db.execute(insert(Organisation).values(name=owner, synthetic=True).on_conflict_do_nothing())
            owner_id = db.scalars(select(Organisation.id).filter_by(name=owner, synthetic=True)).one()
        db.execute(insert(Asset).values(
            hostname=host, environment=row["environment"], tracked=row["tracked"],
            synthetic=True, owner_id=owner_id).on_conflict_do_nothing())
        asset = db.scalars(select(Asset).filter_by(hostname=host, synthetic=True)).one()
        assets[host] = asset.id
        ingest(db, asset)
    db.execute(insert(Dependency).values(
        consumer_id=assets["www.violet.example"], provider_id=assets["payments.vendor.example"],
        synthetic=True).on_conflict_do_nothing())


if __name__ == "__main__":
    with Session(engine) as db, db.begin():
        seed(db)
