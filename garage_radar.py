# garage_radar.py
"""Garage Radar web server: one page plus a small JSON API on top of radar.py.

Run:  python garage_radar.py      then open http://127.0.0.1:8000
"""

from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse

import data_guard
import radar

PAGE = Path(__file__).resolve().parent / "static" / "index.html"
MAX_UPLOAD_BYTES = 2_000_000
UPLOAD_KEY = "upload"

app = FastAPI(title="Garage Radar")
uploads: dict[str, dict] = {}       # the last uploaded file, kept in memory (single-user demo)


@app.get("/")
def page() -> FileResponse:
    """The single-page UI."""
    return FileResponse(PAGE)


@app.get("/api/sources")
def sources() -> dict:
    """Available data sources and the slider's starting point."""
    available = [{"id": key, "label": src["label"]} for key, src in radar.SOURCES.items()]
    if UPLOAD_KEY in uploads:
        available.append({"id": UPLOAD_KEY, "label": f"Uploaded: {uploads[UPLOAD_KEY]['name']}"})
    return {"sources": available, "default_daily_km": radar.default_daily_km()}


@app.get("/api/fleet")
def fleet(
    source: str = "sample",
    daily_km: float = Query(0, ge=0, le=1000),
    horizon_days: int = Query(0, ge=0, le=365),
) -> dict:
    """Ranked cards for a source, optionally projected horizon_days ahead at daily_km per day."""
    if source == UPLOAD_KEY:
        if UPLOAD_KEY not in uploads:
            raise HTTPException(404, "Nothing uploaded yet")
        report = uploads[UPLOAD_KEY]["report"]
    elif source in radar.SOURCES:
        report = radar.load_source(source)
    else:
        raise HTTPException(404, f"Unknown source {source!r}")
    return {"source": source, **radar.fleet_view(report, daily_km, horizon_days)}


@app.post("/api/upload")
async def upload(request: Request, name: str = "upload.json") -> dict:
    """Receive a .json or .csv fleet file as the raw request body and run it through the guard."""
    body = await request.body()
    if len(body) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File is too large (2 MB limit)")
    kind = Path(name).suffix.lower().lstrip(".")
    try:
        report = data_guard.validate_text(body.decode("utf-8-sig"), kind)
    except (ValueError, UnicodeDecodeError) as error:    # includes bad JSON
        raise HTTPException(400, f"Could not read {name}: {error}") from error
    uploads[UPLOAD_KEY] = {"name": Path(name).name, "report": report}
    return {"source": UPLOAD_KEY, "name": Path(name).name}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
