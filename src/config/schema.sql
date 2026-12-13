-- Tabela de usuários da plataforma.
-- Espelha a classe Usuario de src/models/usuario.py.
CREATE TABLE IF NOT EXISTS usuario (
    id_usuario  INTEGER PRIMARY KEY AUTOINCREMENT,
    nome        TEXT    NOT NULL,
    email       TEXT    NOT NULL UNIQUE,
    senha       TEXT    NOT NULL,
    tipo_perfil TEXT    NOT NULL CHECK (tipo_perfil IN ('Doador', 'Recebedor')),
    endereco    TEXT,
    telefone    TEXT
);


-- Espelha a classe material_escolar de src/models/material_escolar.py.
CREATE TABLE IF NOT EXISTS material_escolar (
    id_material  INTEGER PRIMARY KEY,
    id_pedido INTEGER NOT NULL REFERENCES pedido_doacao(id_pedido),
    nome TEXT NOT NULL,
    descricao TEXT,
    estado_conservacao TEXT NOT NULL CHECK (estado_conservacao IN ('Novo', 'Pouco Usado', 'Desgastado')),
    quantidade_disponivel INTEGER NOT NULL 
);


-- Espelha a classe pedido_doacao de src/models/pedido_doacao.py.
CREATE TABLE IF NOT EXISTS pedido_doacao (
    id_pedido  INTEGER PRIMARY KEY,   
    data_pedido TEXT,
    id_usuario INTEGER NOT NULL REFERENCES usuario(id_usuario),
    titulo TEXT NOT NULL,
    descricao TEXT,
    status_pedido TEXT NOT NULL CHECK (status_pedido IN ('Aberto', 'Atendido'))
);