from alembic.config import Config
from alembic.script import ScriptDirectory

from mesto_est.settings import BACKEND_ROOT


def migration_config() -> Config:
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    return config


def expected_heads() -> set[str]:
    return set(ScriptDirectory.from_config(migration_config()).get_heads())
