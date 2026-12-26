"""Web arayüzü ve API."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import veri, vektor, yanit
from .arama import Arama


def arama_kur() -> Arama:
    if not veri.VERITABANI.exists():
        veri.olustur()
    maddeler = veri.maddeleri_oku()
    vektorler = vektor.yukle(maddeler)
    try:
        soru_vektoru = vektor.Vektorlestirici().soru if vektorler is not None else None
    except (ImportError, OSError) as hata:
        print(f"Anlam araması kapalı, yalnızca kelime araması yapılacak: {hata}")
        soru_vektoru = None
    return Arama(maddeler, vektorler, soru_vektoru)


class Soru(BaseModel):
    soru: str = Field(min_length=2, max_length=500)
    adet: int = Field(default=5, ge=1, le=20)


def uygulama_kur(kur=arama_kur) -> FastAPI:
    @asynccontextmanager
    async def yasam(app: FastAPI):
        app.state.arama = kur()
        yield

    app = FastAPI(title="Mevzuat Asistanı", lifespan=yasam)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.get("/", include_in_schema=False)
    def sayfa():
        return FileResponse(Path(__file__).with_name("sayfa.html"))

    @app.get("/durum")
    def durum(request: Request):
        arama = request.app.state.arama
        return {"madde": len(arama.maddeler), "kanun": len(arama.kanun_maddeleri),
                "anlam_aramasi": arama.soru_vektoru is not None, "model": yanit.model_adi()}

    @app.post("/ara")
    def ara(istek: Soru, request: Request):
        return request.app.state.arama.ara(istek.soru, istek.adet)

    @app.post("/cevapla")
    def cevapla(istek: Soru, request: Request):
        """Aramayla aynı maddelerden kısa cevap; Ollama yoksa veya kaynak gösteremediyse null."""
        return {"cevap": yanit.yaz(istek.soru, request.app.state.arama.ara(istek.soru, istek.adet))}

    return app


app = uygulama_kur()
