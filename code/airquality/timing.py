"""Log runtime and preserve results and errors."""

from functools import wraps
import logging
from time import perf_counter

LOGGER = logging.getLogger(__name__)


def timed(function):
    """Log runtime and preserve function metadata and errors."""
    @wraps(function)
    def wrapper(*args, **kwargs):
        """Log duration and status even when the wrapped call raises."""
        start = perf_counter()
        status = "failed"
        try:
            result = function(*args, **kwargs)
            status = "success"
            return result
        finally:
            LOGGER.info("%s: %s in %.6f seconds", function.__name__, status, perf_counter() - start,
                        extra={"function_name": function.__name__, "function_status": status})
    return wrapper
