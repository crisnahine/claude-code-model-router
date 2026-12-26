"""Puts a whole function behind a flag."""
import functools
from typing import Any, Callable, Optional

from flagkit import flags


def gated(key: str, fallback: bool = False, otherwise: Optional[Callable[..., Any]] = None):
    """Run the function when the flag is on for the request's tenant and region, and `otherwise` when it is off.

    The first argument of the function has to be a RequestContext. Without `otherwise` the answer is None when the flag
    is off, which is what callers of an optional feature expect.
    """
    def wrap(fn):
        @functools.wraps(fn)
        def run(ctx, *args, **kwargs):
            if flags.is_on(key, fallback, tenant=ctx.tenant, region=ctx.region, visitor=ctx.visitor):
                return fn(ctx, *args, **kwargs)
            return otherwise(ctx, *args, **kwargs) if otherwise else None
        return run
    return wrap
