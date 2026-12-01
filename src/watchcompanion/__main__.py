import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(name)s %(levelname)s: %(message)s",
    handlers=[logging.StreamHandler()],
    force=True,
)

from watchcompanion.app import main

if __name__ == "__main__":
    main().main_loop()
