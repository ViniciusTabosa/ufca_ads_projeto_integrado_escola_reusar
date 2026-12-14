from src.config.database import conectar
from src.models.pedido_doacao import PedidoDoacao
from src.models.material_escolar import MaterialEscolar
from src.models.pedido_material import MateriaisPedido



def buscar_perfil_usuario(id_usuario: int) -> str | None:
    """Devolve o tipo_perfil do usuário ('Doador' ou 'Recebedor'), ou None se ele não existir."""
    conexao = conectar()
    try:
        linha = conexao.execute(
            "SELECT tipo_perfil FROM usuario WHERE id_usuario = ?",
            (id_usuario,),
        ).fetchone()
        return linha["tipo_perfil"] if linha is not None else None
    finally:
        conexao.close()


# Grava o pedido e seus materiais de uma vez só. Devolve o id gerado pelo banco.
def salvar_pedido(pedido: PedidoDoacao) -> int:
    conexao = conectar()
    try:        
        status = "Aberto" if pedido.pedidoAberto else "Atendido"
        cursor = conexao.execute(
            "INSERT INTO pedido_doacao (data_pedido, id_usuario, titulo, descricao, status_pedido) "
            "VALUES (?, ?, ?, ?, ?)",
            (pedido.data, pedido.recebedor, pedido.titulo, pedido.descricao, status),
        )
        # id que o banco acabou de gerar para o pedido
        id_pedido = cursor.lastrowid

        _inserir_materiais(conexao, id_pedido, pedido)

        conexao.commit()
        return id_pedido
    except Exception:
        # Se algo falhou no meio, desfaz tudo (nada fica gravado pela metade)
        conexao.rollback()
        raise
    finally:
        conexao.close()


# Devolve o pedido com a lista de materiais, ou None se não existir.
def buscar_pedido(id_pedido: int) -> dict | None:
    conexao = conectar()
    try:
        linha = conexao.execute(
            "SELECT id_pedido, id_usuario, titulo, descricao, data_pedido, status_pedido "
            "FROM pedido_doacao WHERE id_pedido = ?",
            (id_pedido,),
        ).fetchone()
        if linha is None:
            return None

        materiais = conexao.execute(
            "SELECT id_material, nome, descricao, estado_conservacao, quantidade_disponivel "
            "FROM material_escolar WHERE id_pedido = ? ORDER BY id_material",
            (id_pedido,),
        ).fetchall()

        pedido = dict(linha)
        pedido["materiais"] = [dict(material) for material in materiais]
        return pedido
    finally:
        conexao.close()


# Lista os pedidos (do mais novo ao mais antigo); filtra por usuário se receber o id.
def listar_pedidos(id_usuario: int | None = None) -> list[dict]:
    conexao = conectar()
    try:
        sql = (
            "SELECT id_pedido, id_usuario, titulo, descricao, data_pedido, status_pedido "
            "FROM pedido_doacao"
        )
        parametros = ()
        if id_usuario is not None:
            sql += " WHERE id_usuario = ?"
            parametros = (id_usuario,)
        linhas = conexao.execute(sql + " ORDER BY id_pedido DESC", parametros).fetchall()

        pedidos = []
        for linha in linhas:
            pedido = dict(linha)
            materiais = conexao.execute(
                "SELECT id_material, nome, descricao, estado_conservacao, quantidade_disponivel "
                "FROM material_escolar WHERE id_pedido = ? ORDER BY id_material",
                (pedido["id_pedido"],),
            ).fetchall()
            pedido["materiais"] = [dict(material) for material in materiais]
            pedidos.append(pedido)
        return pedidos
    finally:
        conexao.close()


# Atualiza título, descrição e status e troca toda a lista de materiais.
def atualizar_pedido(id_pedido: int, pedido: PedidoDoacao) -> None:
    conexao = conectar()
    try:
        status = "Aberto" if pedido.pedidoAberto else "Atendido"
        conexao.execute(
            "UPDATE pedido_doacao SET titulo = ?, descricao = ?, status_pedido = ? "
            "WHERE id_pedido = ?",
            (pedido.titulo, pedido.descricao, status, id_pedido),
        )

        # Os materiais antigos saem e entram os que vieram na requisição.
        conexao.execute("DELETE FROM material_escolar WHERE id_pedido = ?", (id_pedido,))
        _inserir_materiais(conexao, id_pedido, pedido)

        conexao.commit()
    except Exception:
        conexao.rollback()
        raise
    finally:
        conexao.close()


# Apaga o pedido e seus materiais.
def deletar_pedido(id_pedido: int) -> None:
    conexao = conectar()
    try:
        # Primeiro os materiais, porque eles apontam para o pedido (chave estrangeira).
        conexao.execute("DELETE FROM material_escolar WHERE id_pedido = ?", (id_pedido,))
        conexao.execute("DELETE FROM pedido_doacao WHERE id_pedido = ?", (id_pedido,))
        conexao.commit()
    except Exception:
        conexao.rollback()
        raise
    finally:
        conexao.close()


# Insere os materiais do pedido. Não faz commit: quem chama decide quando gravar.
def _inserir_materiais(conexao, id_pedido: int, pedido: PedidoDoacao) -> None:
    for material in pedido.materiais.retornarItens():
        conexao.execute(
            "INSERT INTO material_escolar "
            "(id_pedido, nome, descricao, estado_conservacao, quantidade_disponivel) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                id_pedido,
                material.nome,
                material.descricao,
                material.estado_conservacao,
                material.quantidade_disponivel,
            ),
        )