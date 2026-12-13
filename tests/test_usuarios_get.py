import os

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("SECRET_KEY", "chave-de-teste-local")

from src.config import database  # noqa: E402
from src.main import app  # noqa: E402
from src.repositories.usuario_repository import salvar_usuario  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    banco_teste = tmp_path / "teste.db"
    monkeypatch.setattr(database, "CAMINHO_BANCO", banco_teste)
    database.criar_banco()
    return TestClient(app)


def test_listar_usuarios_vazio(client):
    response = client.get("/usuarios")
    assert response.status_code == 200
    assert response.json() == []


def test_buscar_usuarios_por_id_existente(client):
    # Cria um usuário de teste
    id_usuario = salvar_usuario(
        "Teste", "teste@example.com", "123456", "Doador"
    )
    response = client.get(f"/usuarios/{id_usuario}")
    assert response.status_code == 200
    assert response.json() == {
        "id_usuario": id_usuario,
        "nome": "Teste",
        "email": "teste@example.com",
        "tipo_perfil": "Doador",
    }


def test_buscar_usuarios_por_id_inexistente(client):
    response = client.get("/usuarios/9999")  # ID que não existe
    assert response.status_code == 404
    assert response.json() == {"detail": "Usuário não encontrado"}
