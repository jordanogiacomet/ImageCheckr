# src/files/router.py
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from fastapi.responses import FileResponse
from .service import UploadService

file_router = APIRouter(prefix="/files", tags=["files"])

def get_service():
    return UploadService()

@file_router.post("/upload")
async def upload_file(file: UploadFile = File(...), svc: UploadService = Depends(get_service)):
    ext = file.filename.lower()
    data = await file.read()
    file.file.seek(0)
    return svc.handle_upload(filename=file.filename, file=file.file)

@file_router.post("/verify")
async def verify_file(hash: str | None = None, svc: UploadService = Depends(get_service)):
    """
    - Envie `hash` para verificar um arquivo específico (retornado no /upload).
    - Sem `hash`, verifica o último arquivo enviado em data/uploads/.
    """
    return svc.verify(file_hash=hash)


@file_router.get("/report/{file_hash}")
async def download_report(file_hash: str, svc: UploadService = Depends(get_service)):
    """Retorna o relatório de imagens quebradas para download em CSV."""
    report_path = svc.get_report(file_hash)
    return FileResponse(
        path=report_path,
        media_type="text/csv",
        filename=report_path.name,
    )
