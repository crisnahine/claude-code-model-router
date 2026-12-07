from pathlib import Path

from .yaml_lite import parse


def deep_merge(base, overlay):
    """overlay laid over base: a mapping in both is merged key by key, anything else in overlay replaces base's."""
    out = dict(base)
    for key, value in overlay.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def load(service_dir, env):
    """service.yaml, then config/<env>.yaml laid over it. Production runs with APP_ENV=production."""
    service_dir = Path(service_dir)
    settings = parse((service_dir / "service.yaml").read_text(encoding="utf-8"))
    overlay = service_dir / "config" / f"{env}.yaml"
    if overlay.is_file():
        settings = deep_merge(settings, parse(overlay.read_text(encoding="utf-8")))
    return settings
