import logging

import uvicorn
from pydantic import ValidationError

from mesto_est.logging import configure_logging, log_event
from mesto_est.main import create_app
from mesto_est.settings import Settings


def main() -> int:
    configure_logging("INFO")
    try:
        settings = Settings()
        app = create_app(settings)
    except ValidationError:
        log_event("configuration_invalid", level=logging.ERROR)
        return 1
    except Exception:
        log_event("startup_failed", level=logging.ERROR)
        return 1
    uvicorn.run(app, host=settings.host, port=settings.port, log_config=None, access_log=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
