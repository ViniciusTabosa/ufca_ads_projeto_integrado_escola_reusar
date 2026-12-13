

"""
Ponto de entrada da aplicação web Escola Reusar.

Este arquivo cria o servidor. É ele que fica "escutando" o navegador,
recebendo requisições e devolvendo respostas.
"""

import sqlite3
from pathlib import Path
from uuid import uuid4
from pydantic import BaseModel

from src.models.pedido_doacao import PedidoDoacao
from src.models.material_escolar import MaterialEscolar
from src.models.pedido_material import MateriaisPedido

from fastapi import FastAPI, Form, HTTPException
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from src.config.database import criar_banco
from src.repositories.usuario_repository import (
    buscar_por_email,
    listar_usuarios,
    salvar_usuario,
)
from src.repositories.pedido_repository import (
    atualizar_pedido,
    buscar_pedido,
    buscar_perfil_usuario,
    deletar_pedido,
    listar_pedidos,
    salvar_pedido,
)
from src.utils.seguranca import verificar_senha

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

# Base Models
class RequestMaterial(BaseModel):
    nome: str
    descricao: str
    estado_conservacao: str
    qtd_disponivel: int

class RequestPedido(BaseModel):
    id_usuario: int
    titulo: str
    descricao: str
    materiais: list[RequestMaterial]

class RequestAtualizarPedido(BaseModel):
    titulo: str
    descricao: str
    status_pedido: str
    materiais: list[RequestMaterial]


# Rotas
@app.get("/")
def pagina_inicial():
    """Entrega a landing page do projeto."""
    return FileResponse(PASTA_STATIC / "index.html")


@app.post("/cadastro")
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
        salvar_usuario(nome, email, senha, tipo_perfil)
    except sqlite3.IntegrityError:
        # A coluna email é UNIQUE: o próprio banco barrou a duplicata.
        raise HTTPException(status_code=400, detail="Este e-mail já está cadastrado.")

    # 303 faz o navegador buscar a próxima página com GET. Se fosse um
    # redirecionamento comum, atualizar a página reenviaria o formulário.
    return RedirectResponse(url="/paginas/perfil.html", status_code=303)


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

    return RedirectResponse(url="/paginas/lista-pedidos.html", status_code=303)


@app.get("/usuarios")
def usuarios():
    return listar_usuarios()


@app.get("/status")
def status():
    return {"status": "no ar", "aplicacao": "Escola Reusar"}
ESTADOS_CONSERVACAO = ("Novo", "Pouco Usado", "Desgastado")
STATUS_PEDIDO = ("Aberto", "Atendido")

@app.post("/pedidos", status_code=201)
def criar_pedidos(pedido: RequestPedido):    
    perfil = buscar_perfil_usuario(pedido.id_usuario)
    if perfil is None:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    if perfil != "Recebedor":
        raise HTTPException(status_code=403, detail="Apenas recebedores podem criar pedidos.")

    materiais_solicitados = montar_materiais(pedido.materiais, pedido.id_usuario)

    try:
        pedido_doacao = PedidoDoacao(pedido.id_usuario, pedido.titulo, pedido.descricao, materiais_solicitados)
    except ValueError as erro:
        raise HTTPException(status_code=422, detail=str(erro))


    try:
        id_pedido = salvar_pedido(pedido_doacao)
    except sqlite3.Error:
        raise HTTPException(status_code=500, detail="Erro ao salvar o pedido. Tente novamente.")

    return {"id_pedido": id_pedido, "mensagem": "Pedido criado com sucesso."}


@app.get("/pedidos/{id_pedido}")
def buscar_pedido_por_id(id_pedido: int):
    try:
        pedido = buscar_pedido(id_pedido)
    except sqlite3.Error:
        raise HTTPException(status_code=500, detail="Erro ao buscar o pedido. Tente novamente.")

    if pedido is None:
        raise HTTPException(status_code=404, detail="Pedido não encontrado.")
    return pedido


@app.get("/pedidos")
def listar_todos_pedidos(id_usuario: int | None = None):
    try:
        if id_usuario is not None and buscar_perfil_usuario(id_usuario) is None:
            raise HTTPException(status_code=404, detail="Usuário não encontrado.")
        return listar_pedidos(id_usuario)
    except sqlite3.Error:
        raise HTTPException(status_code=500, detail="Erro ao buscar os pedidos. Tente novamente.")


@app.put("/pedidos/{id_pedido}")
def atualizar_pedido_por_id(id_pedido: int, dados: RequestAtualizarPedido):
    try:
        pedido_atual = buscar_pedido(id_pedido)
    except sqlite3.Error:
        raise HTTPException(status_code=500, detail="Erro ao buscar o pedido. Tente novamente.")
    if pedido_atual is None:
        raise HTTPException(status_code=404, detail="Pedido não encontrado.")

    if dados.status_pedido not in STATUS_PEDIDO:
        raise HTTPException(
            status_code=422,
            detail=f"Status do pedido deve ser um destes: {', '.join(STATUS_PEDIDO)}.",
        )

    id_usuario = pedido_atual["id_usuario"]
    materiais_solicitados = montar_materiais(dados.materiais, id_usuario)

    try:
        pedido_doacao = PedidoDoacao(id_usuario, dados.titulo, dados.descricao, materiais_solicitados)
    except ValueError as erro:
        raise HTTPException(status_code=422, detail=str(erro))
    if dados.status_pedido == "Atendido":
        pedido_doacao.fecharPedido()

    try:
        atualizar_pedido(id_pedido, pedido_doacao)
        return buscar_pedido(id_pedido)
    except sqlite3.Error:
        raise HTTPException(status_code=500, detail="Erro ao atualizar o pedido. Tente novamente.")


@app.delete("/pedidos/{id_pedido}", status_code=204)
def deletar_pedido_por_id(id_pedido: int):
    try:
        if buscar_pedido(id_pedido) is None:
            raise HTTPException(status_code=404, detail="Pedido não encontrado.")
        deletar_pedido(id_pedido)
    except sqlite3.Error:
        raise HTTPException(status_code=500, detail="Erro ao deletar o pedido. Tente novamente.")


def montar_materiais(itens: list[RequestMaterial], id_usuario: int) -> MateriaisPedido:
    if not itens:
        raise HTTPException(status_code=422, detail="O pedido precisa ter pelo menos um material.")

    materiais = MateriaisPedido()
    for posicao, i in enumerate(itens, start=1):
        if i.estado_conservacao not in ESTADOS_CONSERVACAO:
            raise HTTPException(
                status_code=422,
                detail=f"Material {posicao}: estado de conservação deve ser um destes: "
                       f"{', '.join(ESTADOS_CONSERVACAO)}.",
            )
        try:
            material = MaterialEscolar(id_usuario, i.nome, i.descricao, i.estado_conservacao, i.qtd_disponivel)
        except ValueError as erro:
            raise HTTPException(status_code=422, detail=f"Material {posicao}: {erro}")
        materiais.adicionarItens(material)
    return materiais