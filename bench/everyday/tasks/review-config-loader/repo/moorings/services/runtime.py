"""What every service does at its start: read the configuration, set up the log, and listen for a reload."""
import logging
import logging.handlers
import signal

from moorings.conf import ConfigError, load

log = logging.getLogger(__name__)

REQUIRED = {
    "booking": ("database.url", "booking.hold", "queues.booking.placed"),
    "gangway": ("database.url", "gangway.deck.lanes"),
    "tides": ("tides.station", "tides.forecast_url"),
    "billing": ("database.url", "billing.bank_token", "billing.invoice_prefix"),
    "notices": ("queues.notices.listen", "notices.sender"),
    "reports": ("database.url", "reports.folder"),
}


def configure(service, environment, overrides=None, environ=None, root="config"):
    """The configuration of a service, with what it can't do without."""
    return load(service, root=root, environment=environment, environ=environ, overrides=overrides,
                required=REQUIRED.get(service, ()))


def set_up_log(config):
    root = logging.getLogger("moorings")
    for handler in list(root.handlers):
        root.removeHandler(handler)
        handler.close()
    if config.get_bool("logging.to_console"):
        handler = logging.StreamHandler()
    else:
        path = config.get_path("logging.file")
        path.parent.mkdir(parents=True, exist_ok=True)
        handler = logging.handlers.RotatingFileHandler(
            path, maxBytes=config.get_size("logging.max_size"), backupCount=config.get_int("logging.keep"), encoding="utf-8")
    handler.setFormatter(logging.Formatter(config.get("logging.format")))
    root.addHandler(handler)
    root.setLevel(config.get("logging.level").upper())
    for name in config.get_list("logging.quiet", []):
        logging.getLogger(name).setLevel(logging.WARNING)


def reload_or_keep(config):
    """Reads the configuration again. After a mistake in it the service goes on with what it had."""
    try:
        changed = config.reload()
    except ConfigError as error:
        log.error("the configuration was not reloaded: %s", error)
        return False
    log.info("the configuration was reloaded, %d changed", len(changed))
    return True


def start(service, environment, overrides=None):
    config = configure(service, environment, overrides)
    set_up_log(config)

    def log_changed(names):
        if any(name.startswith("logging.") for name in names):
            set_up_log(config)
    config.on_change(log_changed)
    if hasattr(signal, "SIGHUP"):
        signal.signal(signal.SIGHUP, lambda number, frame: reload_or_keep(config))
    log.info("%s starts in %s", service, config.get("environment.name"))
    return config
