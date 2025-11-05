# ImageCheckr

API construída com FastAPI para validar URLs de imagens presentes em planilhas CSV ou XLSX. O serviço faz o upload dos arquivos, verifica cada URL e gera um relatório em CSV com os links quebrados, pronto para download e consumo pelo frontend.

## Funcionalidades
- Upload de arquivos `.csv` ou `.xlsx` com até 50 MB;
- Validação das URLs presentes nas colunas `Principal` e `Complementar`;
- Geração automática de relatório `*_imagens_quebradas.csv` com os registros inválidos;
- Endpoint dedicado para baixar o relatório gerado;
- Estrutura pensada para integração direta com um frontend (ex.: React em `http://localhost:3000`).

## Requisitos
- Python 3.11+
- Pip (ou outra ferramenta compatível)

## Instalação e execução
```bash
# 1. Crie e ative um ambiente virtual (opcional, mas recomendado)
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate

# 2. Instale as dependências
pip install -r requirements.txt

# 3. Inicie a API
uvicorn src._init_:app --reload
```

A aplicação ficará acessível em `http://localhost:8000`. A documentação automática (Swagger) pode ser consultada em `http://localhost:8000/docs`.

## Fluxo típico
1. **Upload** do arquivo via `POST /api/v1/files/upload` com o arquivo no campo `file` (multipart/form-data). A resposta retorna o hash do arquivo armazenado.
2. **Verificação** via `POST /api/v1/files/verify` passando opcionalmente o `hash` obtido no passo anterior. Sem o hash, o serviço usa o arquivo mais recente.
3. **Download** do relatório via `GET /api/v1/files/report/{hash}`. O download retorna o CSV `hash_imagens_quebradas.csv` com as entradas quebradas.

## Estrutura de diretórios relevante
```
src/
  _init_.py          # instancia o FastAPI
  files/
    routes.py       # rotas de upload/verificação/download
    service.py      # regras de negócio e validação das imagens
data/
  uploads/          # arquivos enviados (vazio no repositório, mantido por .gitkeep)
  reports/          # relatórios gerados (vazio no repositório, mantido por .gitkeep)
```

## Respostas de erro comuns
- `400`: formato inválido, arquivo maior que 50 MB ou colunas obrigatórias ausentes.
- `404`: hash informado não encontrado ou relatório ainda não existente.

## Próximos passos sugeridos
- Automatizar testes para o serviço de verificação;
- Configurar CI/CD ao publicar no GitHub ou GitLab;
