from datetime import datetime, timedelta, timezone
import jwt
from fastapi import HTTPException, Request, status
from fastapi.responses import RedirectResponse
from src.config.settings import SECRET_KEY, ALGORITHM, EXPIRA_MINUTOS

NOME_COOKIE = "access_token"

def criar_token(id_usuario: int) -> str:
    """Cria o token que vai ser usado para retornar o id do usuário logado"""
    payload = {
        "sub": str(id_usuario),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=EXPIRA_MINUTOS),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

def redirecionar_logado(url: str, usuario_id: int) -> RedirectResponse:
    """Cria o redirect já com o cookie de login gravado nele."""
    resposta = RedirectResponse(url=url, status_code=303)
    resposta.set_cookie(
        key=NOME_COOKIE,
        value=criar_token(usuario_id),
        httponly=True,
        samesite="lax",
        max_age=EXPIRA_MINUTOS * 60,
        # secure=True,  # ative quando usar HTTPS
    )
    return resposta

def get_usuario_logado_id(request: Request) -> int:
    """Retorna o id do usuário logado atual"""
    token = request.cookies.get(NOME_COOKIE)
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Não autenticado")
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token inválido ou expirado")
    