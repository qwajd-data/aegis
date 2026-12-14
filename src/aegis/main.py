"""Console entrypoint: `python -m aegis`."""

from __future__ import annotations

import uvicorn

from aegis.config import get_settings


def main() -> None:
    settings = get_settings()
    uvicorn.run(
        "aegis.api.app:app",
        host=settings.host,
        port=settings.port,
        factory=False,
    )


if __name__ == "__main__":
    main()
