from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from files.routes import file_router

version = "1.0.0"

app = FastAPI(
    title="ImageCheckr",
    description="Uma API Restful para verificar URLs de imagens em arquivos CSV/XLSX.",
    version=version,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(file_router, prefix="/api/v1/files", tags=["files"])
