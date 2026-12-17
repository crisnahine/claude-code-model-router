"""A usage event is {"account", "units", "ts"}, with ts in whole seconds since the epoch."""


def make(account, units, ts):
    return {"account": account, "units": units, "ts": int(ts)}
