from __future__ import annotations

import asyncio
import uuid
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from make_planche import impose  # reuse existing logic

BASE_DIR = Path(__file__).parent
FRONT_DIR = BASE_DIR / "front"
OUTPUT_DIR = BASE_DIR / "_generated"
OUTPUT_DIR.mkdir(exist_ok=True)

DELETE_DELAY = 10  # seconds before deleting generated file

app = FastAPI(title="Booklet Imposer")

if FRONT_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONT_DIR), html=False), name="front")


@app.get("/", response_class=HTMLResponse)
async def root_index():
    index_path = FRONT_DIR / "index.html"
    if not index_path.exists():
        return HTMLResponse("<h1>Front manquant</h1>", status_code=500)
    return HTMLResponse(index_path.read_text(encoding="utf-8"))


async def schedule_delete(path: Path, delay: int = DELETE_DELAY):
    await asyncio.sleep(delay)
    try:
        if path.exists():
            path.unlink()
    except Exception:
        pass


@app.post("/api/makepdf")
async def makepdf(file: UploadFile = File(...), scheme: int = Form(...),
                  bleed: float = Form(0.0), padding: float = Form(0.0), cutmarks: bool = Form(False)):
    if scheme not in (2, 4, 8):
        raise HTTPException(status_code=400, detail="scheme must be 2,4,8")
    if bleed < 0 or padding < 0:
        raise HTTPException(status_code=400, detail="bleed and padding must be non-negative")
    # save uploaded temp
    suffix = ''.join(Path(file.filename).suffixes) or '.pdf'
    temp_input = OUTPUT_DIR / f"upload-{uuid.uuid4().hex}{suffix}"
    contents = await file.read()
    temp_input.write_bytes(contents)

    out_path = OUTPUT_DIR / f"result-{uuid.uuid4().hex}-booklet-{scheme}.pdf"
    try:
        print('imposing', temp_input, '->', out_path, 'scheme', scheme)
        impose(temp_input, scheme, out_path, bleed=bleed, padding=padding, cut_marks=cutmarks)
    except ValueError as ve:
        # specific validation error
        if temp_input.exists():
            temp_input.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        if temp_input.exists():
            temp_input.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"imposition failed: {e}")
    else:
        # remove input if success
        if temp_input.exists():
            temp_input.unlink(missing_ok=True)

    # schedule deletion of output
    asyncio.create_task(schedule_delete(out_path))
    return {"file": out_path.name}


@app.get("/api/download/{file_name}")
async def download(file_name: str):
    path = OUTPUT_DIR / file_name
    if not path.exists():
        raise HTTPException(status_code=404, detail="file not found")
    return FileResponse(path, filename=file_name, media_type="application/pdf")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/debug/list")
async def list_files():
    return {"files": [p.name for p in OUTPUT_DIR.glob('*') if p.is_file()]}


def run():  # convenience run: uvicorn server:app --reload
    import uvicorn
    import argparse
    parser = argparse.ArgumentParser(description="Run PDF booklet server")
    parser.add_argument('-p', '--port', type=int, default=4545, help='Port to bind (default 4545)')
    parser.add_argument('--reload', action='store_true', help='Enable auto-reload')
    args = parser.parse_args()
    uvicorn.run("server:app", host="0.0.0.0", port=args.port, reload=args.reload)


if __name__ == "__main__":
    run()
