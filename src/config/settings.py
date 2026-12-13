import os
from dotenv import load_dotenv

load_dotenv()  # lê o arquivo .env e carrega as variáveis no ambiente

SECRET_KEY = os.getenv("SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError(
        "A variável de ambiente SECRET_KEY não foi definida. "
        "Crie um arquivo .env com SECRET_KEY=..."
    )

ALGORITHM = "HS256"
EXPIRA_MINUTOS = 60