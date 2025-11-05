from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ExecucaoSchema(BaseModel):
    id: int
    arquivo_nome: str
    arquivo_hash: str
    status: str
    iniciado_em: datetime | None = None
    finalizado_em: datetime | None = None

    model_config = ConfigDict(from_attributes=True)