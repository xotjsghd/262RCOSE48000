"""Run `python -m mathtoon_backend init-db` or `seed` from backend/."""

import argparse

from mathtoon_backend.config import Settings
from mathtoon_backend.db import Database
from mathtoon_backend.seed import seed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init-db", "seed"])
    args = parser.parse_args()
    settings = Settings.from_env()
    db = Database(settings.database_url)
    try:
        db.initialize()
        if args.command == "seed":
            result = seed(db, settings.seed_student_password, settings.seed_admin_password)
            print(f"seed: complete ({result.added} added, {result.refreshed} refreshed)")
        else:
            print(f"{args.command}: complete")
    finally:
        db.engine.dispose()


if __name__ == "__main__":
    main()
