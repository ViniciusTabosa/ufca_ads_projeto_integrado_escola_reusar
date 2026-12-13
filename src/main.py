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


@app.get("/usuarios")
def usuarios():
    """Lista os usuários gravados no banco. Serve para conferir o cadastro."""
    return listar_usuarios()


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
    """Retorna o id do usuário logado atual.

    O id vem da dependência get_usuario_logado_id que lê o cookie
    com o token, valida a assinatura e extrai o id de dentro dele. Se não
    houver token válido, a rota responde 401 antes de executar o código.
    """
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
    """Atualiza os dados do usuário logado de acordo com o id atual.

    Nome e e-mail são obrigatórios. A senha é opcional: somente é gravada
    uma nova senha quando um valor é passado no campo, a nova senha é gravada
    com um novo hash. Como o id vem do token, cada pessoa só consegue editar
    a própria conta. Se o e-mail já pertencer a outra conta, retorna o código 400.
    """
    try:
        encontrado = atualizar_usuario(id_usuario, nome, email, senha or None)
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="Este e-mail já está cadastrado.")

    if not encontrado:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    return buscar_por_id(id_usuario)


@app.delete("/usuario/me")
def excluir_conta(id_usuario: int = Depends(get_usuario_logado_id)):
    """Exclui a conta do usuário atual e encerra a sessão.

    Remove o registro do banco usando o id do token e apaga o cookie de
    login na resposta que recebe o código 204, para o navegador não continuar enviando
    um token de um usuário que não existe mais.
    """
    if not excluir_usuario(id_usuario):
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    resposta = Response(status_code=204)
    resposta.delete_cookie(NOME_COOKIE)
    return resposta

@app.post("/logout")
def fazer_logout():
    """Encerra a sessão do usuário.

    O login é guardado em um cookie com o token, então sair significa
    apagar esse cookie. Depois disso, redireciona para a página inicial.
    """
    resposta = RedirectResponse(url="/", status_code=303)
    resposta.delete_cookie(NOME_COOKIE)
    return resposta