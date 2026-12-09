import logging

logging.basicConfig(
    format="%(asctime)s %(levelname)s\t%(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    level=logging.INFO,
)

logger = logging.getLogger()


def main():
    logger.info("assign_fields.py is deprecated; use the per-division PuLP scripts.")


if __name__ == "__main__":
    main()
