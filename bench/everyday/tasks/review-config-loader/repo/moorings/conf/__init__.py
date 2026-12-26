"""The configuration of a service. docs/config/ says what it promises, docs/config/in-code.md how to use it.

Import from here only. The modules below may change at any time.
"""
from moorings.conf.config import Config
from moorings.conf.errors import BadValue, ConfigError, FileProblem, MissingKey
from moorings.conf.loader import load

__all__ = ["BadValue", "Config", "ConfigError", "FileProblem", "MissingKey", "load"]
