"""Explicit, offline demonstration bootstrap. Run after alembic upgrade head."""
import argparse
import json

from sqlalchemy.orm import Session

import catalog_api
import discovery
import intelligence
import monitoring
import pipeline
import priorities
import supply_api
import threats
from db import engine
from seed import seed


def supply_demo(db):
    intelligence.start(intelligence.Input(fixture="components-v1"), db)
    supply_api.process(supply_api.Request(fixture="supply-v1"), db)


def upstream(db):
    seed(db)
    run = discovery.start(discovery.Request(fixture="violet-v1"), db)
    if not pipeline.usable_discovery(run):
        raise RuntimeError("Discovery failed. Inspect discovery history before retrying.")
    print(json.dumps(dict(discovery=run.status, rejected=run.errors)))
    catalog_api.start(catalog_api.Request(fixture="services-v1"), db)
    supply_demo(db)
    threats.process(threats.Command(action="Load cache"), db)


def demonstration(db):
    upstream(db)
    print(json.dumps(priorities.run(priorities.Run(fixture="violet-v1"), db)))
    result = monitoring.execute(db, "Manual")
    print(json.dumps(result))
    if result["status"] == "Failed":
        raise RuntimeError("Inspect monitoring history before retrying.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", required=True)
    parser.parse_args()
    with Session(engine) as session:
        demonstration(session)
