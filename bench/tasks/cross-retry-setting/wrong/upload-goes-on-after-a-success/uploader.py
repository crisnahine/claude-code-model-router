import config


def upload(path, put):
    """Call put(path) until it succeeds, `retries` attempts at most."""
    done = False
    attempts = 0
    while attempts < config.load()["retries"]:
        done = bool(put(path)) or done
        attempts += 1
    return done
