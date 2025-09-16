# Booklet / Planche PDF Imposition

Create imposed (print‑ready) booklet PDFs from a single linear PDF. Supports simple 2, 4 and 8 logical pages per physical sheet workflows for quick mockups, zines and folded signatures.

## ✨ Features

* 2 / 4 / 8 logical pages per sheet
* Automatic booklet page ordering (with blank padding when required in CLI mode)
* Optional bleed, outer padding, simple cut / trim marks
* 8‑up layout rotates bottom quadrants automatically for correct orientation after folding
* FastAPI web UI for drag‑and‑drop imposition
* Temporary output auto‑cleanup (server deletes generated files after 10s)

## 📦 Installation

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Python 3.9+ recommended.

## 🚀 Command Line Usage

Output file (if not specified) is written next to the input as: `input-booklet-<N>.pdf`.

```bash
# 4‑up booklet (page count must be multiple of 4)
python make_planche.py input.pdf -n 4

# 8‑up (double fold) – page count multiple of 8
python make_planche.py input.pdf -n 8

# Simple pass‑through duplex with forced landscape rotation
python make_planche.py input.pdf -n 2 --landscape

# Add 6pt bleed, 20pt padding, cut marks
python make_planche.py input.pdf -n 4 --bleed 6 --padding 20 --cut-marks

# Custom destination path
python make_planche.py input.pdf -n 4 -o custom-output.pdf
```

### Options
* `-n {2,4,8}`: Imposition scheme.
* `--bleed <points>`: Existing bleed amount (PDF points; 72 pt = 1 inch).
* `--padding <points>`: Extra margin around whole imposed sheet.
* `--cut-marks`: Draw outward corner marks (N=4 & N=8). With bleed > 0 they reference the trim line.
* `--landscape`: Rotate pages for N=2 pass‑through when source is portrait.
* `-o <path>`: Explicit output path.

### Exit / Validation Errors
If page count isn't a valid multiple for the chosen scheme the script exits with a message telling how many blanks to add.

## 🌐 Web Application (FastAPI)

An optional lightweight UI is provided in `server.py` + static assets in `front/`.

Run the server:

```bash
python server.py          # port 4545 (default)
python server.py -p 8000  # custom port
python server.py -p 8000 --reload  # dev autoreload (uvicorn)
```

Open: http://localhost:4545/

### UI Capabilities
* Drag & drop or file picker
* Pick scheme (2 / 4 / 8)
* Bleed, padding, cut marks toggles
* Progress states & automatic download
* Auto cleanup: generated PDF deleted ~10s after creation

### API Endpoints
| Method | Path | Description |
| ------ | ---- | ----------- |
| POST | `/api/makepdf` | multipart: `file`, `scheme`, `bleed`, `padding`, `cutmarks` (optional) → returns JSON `{file}` |
| GET | `/api/download/{file}` | Download previously generated PDF |
| GET | `/health` | Simple liveness probe |
| GET | `/debug/list` | (Dev) List temp generated files |

Sample curl:
```bash
curl -F "file=@input.pdf" -F scheme=4 -F bleed=6 -F padding=20 -F cutmarks=true http://localhost:4545/api/makepdf
```

Then:
```bash
curl -O http://localhost:4545/api/download/<returned-file-name>
```

## 🧠 How Layout Works

| Scheme | Layout | Notes |
| ------ | ------ | ----- |
| 2 | Pass‑through | Optional rotate to landscape |
| 4 | Two logical pages side by side | Sheet width = 2× source width |
| 8 | 2×2 grid (4 per side, 8 per sheet) | Bottom quadrants rotated 180° |

For 4 & 8 the code enforces page count multiples (no implicit blank insertion server‑side to avoid silent content shifts). The CLI recommends how many blanks to add if needed.

## 📝 Assumptions
* All pages in source PDF share identical dimensions.
* No color management, overprint, registration or creep adjustments.
* For N=8: bottom row logical pages are rotated 180° so they read upright after a horizontal fold.

## ⚠️ Limitations
* Only schemes 2, 4, 8 implemented.
* Mixed page sizes not handled.
* No automatic detection of existing orientation beyond N=2 rotate flag.
* Cut marks are basic (no hairline color registration targets).

## 🧪 Quick Local Test
Use a small sample PDF (e.g. export 8 numbered pages) then:
```bash
python make_planche.py sample.pdf -n 4 --cut-marks --padding 12
```
Check output visually (Okular, Evince, Preview) and print a sheet to confirm folding.

## 🧹 Cleanup Behavior
CLI outputs stay until you remove them. Server outputs are placed in `_generated/` and deleted ~10s after creation (see `DELETE_DELAY` in `server.py`).

## 🔍 Troubleshooting
| Symptom | Cause | Fix |
| ------- | ----- | --- |
| Error: must be multiple of 4/8 | Page count mismatch | Add blank pages (export extra blanks) |
| Rotated / upside pages (N=8) | Viewing without folding | Physically fold test sheet to validate orientation |
| Missing cut marks | Not using `--cut-marks` or scheme=2 | Add flag / switch scheme |
| Output size unexpected | Source pages not uniform | Normalize pages before imposing |

## 🤝 Contributing
Small tool—open an issue or PR for bugs or layout improvements. Ideas welcome (creep, signatures, multi-size, booklet ranges).

## 🗺 Future Ideas
* General signature sizing parameter
* Automatic rotation/scale heuristics
* Optional creep & gutter guides
* Registration / fold marks and safe area overlays
* Mixed size handling & orientation detection
* Web drag multi-file combining

## 📄 License
MIT (add LICENSE file if distributing publicly).

---
Happy folding & printing!
