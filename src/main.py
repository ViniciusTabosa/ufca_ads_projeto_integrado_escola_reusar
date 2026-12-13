"""
Ponto de entrada da aplicação web Escola Reusar.

Este arquivo cria o servidor. É ele que fica "escutando" o navegador,
recebendo requisições e devolvendo respostas.
"""

import sqlite3
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, APIRouter, Response, Depends
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.config.database import criar_banco
from src.repositories.usuario_repository import (
    buscar_por_email,
    listar_usuarios,
    salvar_usuario,
    buscar_por_id,
    excluir_usuario,
    atualizar_usuario,
)
from src.utils.seguranca import verificar_senha
from src.utils.auth import NOME_COOKIE, get_usuario_logado_id, redirecionar_logado

# local src
PASTA_SRC = Path(__file__).resolve().parent

# Front-end (HTML, CSS e imagens)
PASTA_STATIC = PASTA_SRC / "static"

# objeto da aplicação
app = FastAPI(title="Escola Reusar")

# Garante que o banco e as tabelas existem
criar_banco()


# Arquivos estáticos: CSS, imagens e as páginas HTML.
app.mount("/css", StaticFiles(directory=PASTA_STATIC / "css"), name="css")
app.mount("/imgs", StaticFiles(directory=PASTA_STATIC / "imgs"), name="imgs")
app.mount("/paginas", StaticFiles(directory=PASTA_STATIC / "paginas"), name="paginas")


# Rotas
@app.get("/")
def pagina_inicial():
    """Entrega a landing page do projeto."""
    return FileResponse(PASTA_STATIC / "index.html")


@app.post("/login")
def fazer_login(email: str = Form(...), senha: str = Form(...)):
    """Confere e-mail e senha e libera o acesso.

    A senha digitada nunca é comparada diretamente com o banco: calcula-se
    o hash dela e compara-se com o hash guardado.
    """
    usuario = buscar_por_email(email)

    # Mesma mensagem para e-mail inexistente e senha errada, de propósito:
    # respostas diferentes revelariam quais e-mails estão cadastrados.
    if usuario is None or not verificar_senha(senha, usuario["senha"]):
        raise HTTPException(status_code=401, detail="E-mail ou senha incorretos.")
    
    return redirecionar_logado("/paginas/lista-pedidos.html", usuario["id_usuario"])


class UsuarioResponse(BaseModel):
    """Modelo de resposta pública de um usuário (sem expor a senha)."""

    id_usuario: int = Field(..., examples=[1], description="ID único do usuário")
    nome: str = Field(..., examples=["Pablo"], description="Nome completo")
    email: str = Field(
        ..., examples=["pablo@email.com"], description="E-mail cadastrado"
    )
    tipo_perfil: str = Field(
        ...,
        examples=["Recebedor"],
        description="Tipo de perfil: 'Doador' ou 'Recebedor'",
    )


@app.get(
    "/usuarios",
    tags=["Usuários"],
    summary="Listar todos os usuários",
    response_model=list[UsuarioResponse],
    status_code=200,
)
def usuarios():
    """Retorna a lista de todos os usuários cadastrados no banco.

    Por segurança, o campo `senha` nunca é incluído na resposta.
    """
    return listar_usuarios()


@app.get(
    "/usuarios/{id_usuario}",
    tags=["Usuários"],
    summary="Buscar usuário por ID",
    response_model=UsuarioResponse,
    status_code=200,
    responses={
        404: {
            "description": "Usuário não encontrado",
            "content": {
                "application/json": {
                    "example": {"detail": "Usuário não encontrado"}
                }
            },
        }
    },
)
def get_usuario_by_id(id_usuario: int):
    """Busca um usuário específico pelo seu `id_usuario`.

    Retorna **200 OK** com os dados públicos do usuário ou **404 Not Found**
    caso o ID informado não exista no banco.
    """
    usuario = buscar_por_id(id_usuario)
    if usuario is None:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    return usuario


@app.get("/status")
def status():
    """Rota simples para conferir se o servidor está de pé."""
    return {"status": "no ar", "aplicacao": "Escola Reusar"}


@app.post("/usuario")
def cadastrar_usuario(
    nome: str = Form(...),
    email: str = Form(...),
    senha: str = Form(...),
    tipo_perfil: str = Form(...),
):
    """Recebe o formulário de cadastro e grava o usuário no banco.

    Form(...) diz ao FastAPI: "este valor vem de um campo de formulário
    HTML, e é obrigatório". O nome do parâmetro tem que ser igual ao
    atributo name= do <input> na página.
    """
    try:
        id_usuario = salvar_usuario(nome, email, senha, tipo_perfil)
    except sqlite3.IntegrityError:
        # A coluna email é UNIQUE: o próprio banco barrou a duplicata.
        raise HTTPException(status_code=400, detail="Este e-mail já está cadastrado.")

    # 303 faz o navegador buscar a próxima página com GET. Se fosse um
    # redirecionamento comum, atualizar a página reenviaria o formulário.
    return redirecionar_logado("/paginas/perfil.html", id_usuario)

@app.get("/usuario/me")
def meu_perfil(id_usuario: int = Depends(get_usuario_logado_id)):
    usuario = buscar_por_id(id_usuario)
    if usuario is None:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    return usuario

@app.put("/usuario/me")
def editar_usuario(
    nome: str = Form(...),
    email: str = Form(...),
    senha: str | None = Form(None),  # opcional: só troca se vier preenchida
    id_usuario: int = Depends(get_usuario_logado_id),
):
    try:
        encontrado = atualizar_usuario(id_usuario, nome, email, senha or None)
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="Este e-mail já está cadastrado.")

    if not encontrado:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    return buscar_por_id(id_usuario)


@app.delete("/usuario/me")
def excluir_conta(id_usuario: int = Depends(get_usuario_logado_id)):
    if not excluir_usuario(id_usuario):
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    resposta = Response(status_code=204)
    resposta.delete_cookie(NOME_COOKIE)
    return resposta

@app.post("/logout")
def fazer_logout():
    resposta = RedirectResponse(url="/", status_code=303)
    resposta.delete_cookie(NOME_COOKIE)
    return resposta