"""Service settings: service.yaml with the environment's file laid over it."""
from .loader import deep_merge, load

__all__ = ["deep_merge", "load"]
