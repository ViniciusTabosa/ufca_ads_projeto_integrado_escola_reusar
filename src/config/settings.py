import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

# src/config/settings.py -> sobe duas pastas até a raiz do projeto
RAIZ = Path(__file__).resolve().parents[2]
ARQUIVO_ENV = RAIZ / ".env"

load_dotenv(ARQUIVO_ENV)  # lê o arquivo .env e carrega as variáveis no ambiente

def _obter_secret_key() -> str:
    """Usa a SECRET_KEY existente ou gera uma nova e grava no .env."""
    chave = os.getenv("SECRET_KEY")
    if chave:
        return chave

    chave = secrets.token_hex(32)
    with open(ARQUIVO_ENV, "a", encoding="utf-8") as arquivo:
        arquivo.write(f"\nSECRET_KEY={chave}\n")
    os.environ["SECRET_KEY"] = chave
    return chave

SECRET_KEY = _obter_secret_key()
ALGORITHM = "HS256"
EXPIRA_MINUTOS = 60