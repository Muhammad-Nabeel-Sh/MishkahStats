"""Shared FastAPI dependencies for the engine routers (audit S4)."""

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

from datasets import DatasetManager


def get_datasets(request: Request) -> DatasetManager:
    """Resolve the per-app DatasetManager from the request's app state."""
    return request.app.state.datasets


def http_for(exc: Exception) -> HTTPException:
    """Map the engine's domain exceptions to HTTP errors.

    Used by endpoints that catch a *broad* Exception (KeyError/ValueError are
    otherwise handled by the app-level handlers registered in ``main.py``).
    """
    if isinstance(exc, KeyError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, ValueError):
        return HTTPException(status_code=400, detail=str(exc))
    return HTTPException(status_code=500, detail=str(exc))


# Handlers registered on the app so bare KeyError/ValueError that escape a
# route are converted consistently (404 / 400 with the exception message).
_KEYERROR_HANDLER = lambda _request, exc: JSONResponse(status_code=404, content={"detail": str(exc)})  # noqa: E731
_VALUEERROR_HANDLER = lambda _request, exc: JSONResponse(status_code=400, content={"detail": str(exc)})  # noqa: E731


def install_exception_handlers(app):
    app.add_exception_handler(KeyError, _KEYERROR_HANDLER)
    app.add_exception_handler(ValueError, _VALUEERROR_HANDLER)