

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
from src.repositories.pedido_repository import (
    atualizar_pedido,
    buscar_pedido,
    buscar_perfil_usuario,
    deletar_pedido,
    listar_pedidos,
    salvar_pedido,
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
