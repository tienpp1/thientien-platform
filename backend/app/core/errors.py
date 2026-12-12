from fastapi.responses import JSONResponse


def error_response(status_code: int, code: str, message_vi: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"code": code, "message_vi": message_vi, "detail": None},
    )
