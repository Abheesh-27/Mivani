"""FastAPI app: serves the plain HTML/JS frontend and a small JSON API.

Run from the project root:  uvicorn backend.app:app --port 8000
All real logic lives in service.py.
"""
import logging

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import config, sarvam, service

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

app = FastAPI(title="Mivani", docs_url=None, redoc_url=None)


class NewSession(BaseModel):
    language: str


class ReportPayload(BaseModel):  # noqa: N801 - kept simple on purpose
    summary: str = ""
    advice: list[str] = []
    medicines: list[dict] = []
    follow_up: str = ""
    explain: str = ""


class TextPayload(BaseModel):
    text: str


class TtsPayload(BaseModel):
    text: str
    language: str = "te"


@app.exception_handler(service.ServiceError)
async def service_error_handler(_request, exc: service.ServiceError):
    return JSONResponse({"error": str(exc)}, status_code=exc.status)


async def _read(upload: UploadFile | None):
    if upload is None:
        return None, "audio/wav"
    data = await upload.read()
    return (data or None), (upload.content_type or "audio/wav")


@app.get("/api/health")
async def health():
    return service.health()


@app.post("/api/session")
async def create_session(body: NewSession):
    return service.create_session(body.language)


@app.post("/api/session/{sid}/answer")
async def answer(sid: str, index: int = Form(...), audio: UploadFile | None = File(None)):
    data, ctype = await _read(audio)
    return await service.record_answer(sid, index, data, ctype)


@app.post("/api/session/{sid}/answer-text")
async def answer_text(sid: str, body: dict):
    return await service.record_text(sid, int(body.get("index", -1)), str(body.get("text", "")))


@app.post("/api/session/{sid}/skip")
async def skip(sid: str, body: dict | None = None):
    index = int((body or {}).get("index", -1))
    return service.skip_answer(sid, index)


@app.post("/api/session/{sid}/finish")
async def finish(sid: str):
    return await service.finish_session(sid)


@app.get("/api/session/{sid}")
async def patient_view(sid: str):
    return service.patient_view(sid)


@app.get("/api/doctor/latest")
async def doctor_latest():
    return {"session": service.latest_session(), "queue": service.queue()}


@app.get("/api/doctor/session/{sid}")
async def doctor_session(sid: str):
    return service.doctor_session(sid)


@app.get("/api/doctor/queue")
async def doctor_queue():
    return {"queue": service.queue()}


@app.post("/api/session/{sid}/doctor-audio")
async def doctor_audio(sid: str, audio: UploadFile | None = File(None)):
    data, ctype = await _read(audio)
    return await service.doctor_audio(sid, data, ctype)


@app.post("/api/session/{sid}/doctor-transcribe")
async def doctor_transcribe(sid: str, audio: UploadFile | None = File(None)):
    data, ctype = await _read(audio)
    return await service.doctor_transcribe(sid, data, ctype)


@app.post("/api/session/{sid}/doctor-text")
async def doctor_text(sid: str, body: TextPayload):
    return await service.doctor_text(sid, body.text)


@app.post("/api/session/{sid}/submit")
async def submit(sid: str, body: ReportPayload):
    return await service.submit_advice(sid, body.model_dump())


@app.get("/api/diagnose")
async def diagnose():
    """Open http://localhost:8000/api/diagnose to see exactly which live service is failing."""
    return await service.diagnose()


@app.get("/api/tts")
async def tts_get(text: str = "", lang: str = "te"):
    """Streaming voice: audio starts playing before the whole sentence is made.

    Returns 204 (no body) when the Sarvam voice cannot be used, so the browser
    falls back to its own voice instead of waiting for silence.
    """
    text = (text or "").strip()
    if not text:
        return Response(status_code=204)
    if not (lang == "en" or lang in config.VOICES):
        return Response(status_code=204, headers={"X-Voice-Fallback": "unknown language"})
    if not config.has_sarvam():
        return Response(status_code=204, headers={"X-Voice-Fallback": "no Sarvam key"})

    cached = sarvam.cached_audio(text, lang)
    if cached:
        return Response(content=cached, media_type="audio/mpeg",
                        headers={"Cache-Control": "private, max-age=86400"})

    agen = sarvam.tts_stream(text, lang)
    try:
        first = await agen.__anext__()          # fail here, before the response starts
    except (StopAsyncIteration, sarvam.SarvamError, Exception) as exc:  # noqa: BLE001
        reason = str(exc).encode("ascii", "ignore").decode()[:140] or "voice unavailable"
        return Response(status_code=204, headers={"X-Voice-Fallback": reason})

    async def body():
        yield first
        try:
            async for chunk in agen:
                yield chunk
        except Exception:  # noqa: BLE001 - the download just ends early
            return

    return StreamingResponse(body(), media_type="audio/mpeg", headers={
        "Cache-Control": "private, max-age=86400",
        "X-Accel-Buffering": "no",
    })


@app.post("/api/tts")
async def tts_post(body: TtsPayload):
    """Whole audio in one response (kept for older clients and for testing)."""
    audio, reason = await service.tts(body.text, body.language)
    if audio is None:
        return Response(status_code=204,
                        headers={"X-Voice-Fallback": reason.encode("ascii", "ignore").decode()[:150]})
    return Response(content=audio, media_type="audio/mpeg",
                    headers={"Cache-Control": "private, max-age=86400"})


@app.middleware("http")
async def revalidate_frontend(request, call_next):
    """Never let a browser keep an edited app.js/voice.js.

    StaticFiles sends no Cache-Control, so Chrome is free to reuse a cached copy
    for hours. A stale script paired with fresh markup is how "tap a language and
    nothing happens" bugs appear; revalidating each load costs one 304.
    """
    response = await call_next(request)
    path = request.url.path
    ext = path.rsplit(".", 1)[-1].lower() if "." in path.rsplit("/", 1)[-1] else ""
    if not path.startswith("/api/") and ext in {"", "html", "js", "css"}:
        response.headers["Cache-Control"] = "no-cache, must-revalidate"
    return response


# Plain HTML/JS/CSS, no build step. Mounted last so /api/* wins.
app.mount("/", StaticFiles(directory=str(config.FRONTEND_DIR), html=True), name="frontend")
