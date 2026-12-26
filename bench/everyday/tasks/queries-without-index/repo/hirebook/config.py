"""Settings, all from the environment."""
import os


class ConfigError(Exception):
    pass


def required(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise ConfigError(f"{name} is not set")
    return value


def dsn():
    return required("HIREBOOK_DSN")


def mail_host():
    return os.environ.get("HIREBOOK_MAIL_HOST", "localhost")


def statement_timeout_ms(job=False):
    """Pages give up after five seconds. A nightly job may take ten minutes."""
    return 600_000 if job else 5_000
