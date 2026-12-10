from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg.errors import UniqueViolation


class AppError(Exception):
    def __init__(self, status: int, detail: str):
        self.status, self.detail = status, detail
        super().__init__(detail)


def not_found(detail="Registro não encontrado."):
    return AppError(404, detail)


def dependency(detail):
    return AppError(503, detail)


def install_errors(app: FastAPI):
    @app.exception_handler(AppError)
    def application_error(request: Request, error: AppError):
        return JSONResponse({"status": error.status, "detail": error.detail}, status_code=error.status,
                            media_type="application/problem+json")

    @app.exception_handler(UniqueViolation)
    def duplicate(request: Request, error: UniqueViolation):
        return JSONResponse({"status": 409, "detail": "Registro duplicado ou em uso."}, status_code=409,
                            media_type="application/problem+json")

    @app.exception_handler(RequestValidationError)
    def invalid(request: Request, error: RequestValidationError):
        errors = [".".join(map(str, e["loc"])) + ": " + e["msg"] for e in error.errors()]
        return JSONResponse({"status": 400, "detail": "Verifique os campos informados.", "errors": errors}, status_code=400,
                            media_type="application/problem+json")
