from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

CODIGOS_ERRO = {
    400: "REQUISICAO_INVALIDA",
    401: "NAO_AUTENTICADO",
    403: "ACESSO_NEGADO",
    404: "NAO_ENCONTRADO",
    409: "CONFLITO",
    422: "DADOS_INVALIDOS",
    500: "ERRO_INTERNO",
    502: "ERRO_SERVICO_EXTERNO",
}


def registrar_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def tratar_http_exception(request: Request, exc: StarletteHTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "codigo": CODIGOS_ERRO.get(exc.status_code, "ERRO"),
                "mensagem": str(exc.detail),
                "detalhes": [],
            },
        )

    @app.exception_handler(RequestValidationError)
    async def tratar_validacao(request: Request, exc: RequestValidationError):
        detalhes = [
            f"{'.'.join(str(p) for p in e['loc'] if p != 'body')}: {e['msg']}"
            for e in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={
                "codigo": CODIGOS_ERRO[422],
                "mensagem": "Dados inválidos",
                "detalhes": detalhes,
            },
        )

    @app.exception_handler(Exception)
    async def tratar_erro_inesperado(request: Request, exc: Exception):
        return JSONResponse(
            status_code=500,
            content={
                "codigo": CODIGOS_ERRO[500],
                "mensagem": "Erro interno do servidor",
                "detalhes": [],
            },
        )
