# src/files/service.py
import hashlib
from pathlib import Path
from typing import BinaryIO, Optional

import pandas as pd
import requests
from fastapi import HTTPException, status

# -----------------------------------------------------------
# Configurações
# -----------------------------------------------------------
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB
ALLOWED_EXTENSIONS = {".csv", ".xlsx"}
UPLOAD_DIR = Path("data/uploads")
REPORTS_DIR = Path("data/reports")

TIMEOUT = 6
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "ApolloGestao-ImageCheck/1.0"})

# -----------------------------------------------------------
# Utilidades
# -----------------------------------------------------------
def _validar_imagem(url: str) -> bool:
    """GET com stream; exige 200 + content-type image/* + ao menos 1 chunk."""
    try:
        r = SESSION.get(url.strip(), timeout=TIMEOUT, stream=True, allow_redirects=True)
        ct = (r.headers.get("content-type") or "").lower()
        ok = (r.status_code == 200) and ("image" in ct)
        if ok:
            for chunk in r.iter_content(chunk_size=256):
                if chunk:
                    ok = True
                    break
            else:
                ok = False
        r.close()
        return ok
    except Exception:
        return False


def _latest_file_in(dirpath: Path, exts: set[str]) -> Optional[Path]:
    files = [p for p in dirpath.glob("*") if p.suffix.lower() in exts and p.is_file()]
    if not files:
        return None
    return max(files, key=lambda p: p.stat().st_mtime)


# -----------------------------------------------------------
# Serviço
# -----------------------------------------------------------
class UploadService:
    def __init__(self):
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    # ---------- UPLOAD ----------
    def handle_upload(self, filename: str, file: BinaryIO) -> dict:
        ext = Path(filename).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Não reconheci o formato. Envie CSV ou XLSX.",
            )

        if hasattr(file, "seek"):
            file.seek(0)
        content = file.read()
        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="O arquivo passou do tamanho máximo (50 MB). Envie um arquivo menor.",
            )
        if hasattr(file, "seek"):
            file.seek(0)

        arquivo_hash = hashlib.sha256(content).hexdigest()
        destino = UPLOAD_DIR / f"{arquivo_hash}{ext}"
        if not destino.exists():
            destino.write_bytes(content)

        return {
            "status": "stored",
            "hash": arquivo_hash,
            "stored_path": str(destino),
            "ext": ext,
        }

    # ---------- VERIFY ----------
    def verify(self, file_hash: Optional[str] = None) -> dict:
        """
        Se 'file_hash' for informado, procura 'data/uploads/{hash}.csv' ou '{hash}.xlsx'.
        Caso contrário, usa o último arquivo enviado (por mtime) em data/uploads/.
        Gera relatório CSV com URLs de imagens quebradas.
        """
        target: Optional[Path] = None

        if file_hash:
            csv_path = UPLOAD_DIR / f"{file_hash}.csv"
            xlsx_path = UPLOAD_DIR / f"{file_hash}.xlsx"
            if csv_path.exists():
                target = csv_path
            elif xlsx_path.exists():
                target = xlsx_path
            else:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Arquivo não encontrado para o hash informado.",
                )
        else:
            target = _latest_file_in(UPLOAD_DIR, ALLOWED_EXTENSIONS)
            if not target:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Nenhum arquivo encontrado para verificação.",
                )
            file_hash = target.stem  # nome sem extensão

        summary = self._validar_imagens_arquivo(target)
        if summary is None:
            # Estrutura não compatível, mas o arquivo existe
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Arquivo não possui as colunas esperadas "
                    "(NP, Etiqueta np, Descrição, Usuario, Principal, Complementar)."
                ),
            )

        return {
            "status": "verified",
            "hash": file_hash,
            "input_file": str(target),
            **summary,
        }

    def get_report(self, file_hash: str) -> Path:
        """Retorna o caminho do relatório CSV gerado para o hash informado."""
        report_path = REPORTS_DIR / f"{file_hash}_imagens_quebradas.csv"
        if not report_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Relatório não encontrado para o hash informado.",
            )
        return report_path

    # ---------- Lógica de verificação ----------
    def _validar_imagens_arquivo(self, path: Path) -> Optional[dict]:
        ext = path.suffix.lower()
        if ext == ".csv":
            df = pd.read_csv(path, dtype=str).fillna("")
        elif ext == ".xlsx":
            # requer openpyxl instalado
            df = pd.read_excel(path, dtype=str).fillna("")
        else:
            return None

        # Colunas mínimas exigidas
        id_cols = ["NP", "Etiqueta np", "Descrição", "Usuario"]
        needed = id_cols + ["Principal", "Complementar"]
        if any(col not in df.columns for col in needed):
            return None

        # Transforma colunas Principal/Complementar em linhas, aceita múltiplas URLs separadas por vírgula
        long_df = df.melt(
            id_vars=id_cols,
            value_vars=["Principal", "Complementar"],
            var_name="Tipo",
            value_name="URL",
        )
        long_df["URL"] = long_df["URL"].astype(str)
        long_df = long_df[long_df["URL"].str.strip() != ""]
        long_df["URL"] = long_df["URL"].str.split(r"\s*,\s*", regex=True)
        long_df = long_df.explode("URL", ignore_index=True)
        long_df["URL"] = long_df["URL"].str.strip()
        long_df = long_df[long_df["URL"] != ""]
        long_df = long_df.drop_duplicates(subset=id_cols + ["URL"])

        total_urls = int(len(long_df))
        quebradas = []
        for _, row in long_df.iterrows():
            url = row["URL"]
            ok = _validar_imagem(url)
            print(f"Verificando: {url} -> {'OK' if ok else 'Quebrado'}")
            if not ok:
                quebradas.append({
                    "NP": row["NP"],
                    "Etiqueta np": row["Etiqueta np"],
                    "Descrição": row["Descrição"],
                    "Usuario": row["Usuario"],
                    "URL": url,
                    "Status": "Quebrado ❌",
                })
                print(f"Imagem quebrada: {url}")

        out_df = pd.DataFrame(
            quebradas, columns=["NP", "Etiqueta np", "Descrição", "Usuario", "URL", "Status"]
        )
        report_path = REPORTS_DIR / f"{path.stem}_imagens_quebradas.csv"
        out_df.to_csv(report_path, index=False)

        return {
            "image_check_total_urls": total_urls,
            "image_check_broken_count": int(len(out_df)),
            "image_check_report": str(report_path),
        }
