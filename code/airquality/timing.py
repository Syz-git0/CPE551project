"""Log elapsed time and outcome without changing a function's result or error."""

from functools import wraps
import logging
from time import perf_counter

LOGGER = logging.getLogger(__name__)


def timed(function):
    """Use perf_counter and preserve both function metadata and original errors."""
    @wraps(function)
    def wrapper(*args, **kwargs):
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
