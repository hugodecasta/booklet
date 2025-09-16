# Booklet / Planche PDF Imposition

`make_planche.py` creates simple imposed PDFs suitable for booklet or folded signature style printing.

## Supported modes

* N=2: Pass-through (recto/verso). Just copies pages (optionally rotate with `--landscape`).
* N=4: Classic booklet. Two logical pages per side. Output sheet width is 2x source width.
* N=8: 4 logical pages per side arranged 2x2 (total 8 per sheet) for double fold then trim.

## Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## CLI Usage (Script)

Basic examples:

```bash
# 4-up booklet (must have page count multiple of 4)
python make_planche.py input.pdf -n 4

# 8-up nested double-fold (page count multiple of 8)
python make_planche.py input.pdf -n 8

# Simple duplex pass-through forcing landscape orientation
python make_planche.py input.pdf -n 2 --landscape

# Add 6pt bleed around each logical page and 20pt outer sheet padding with cut marks
python make_planche.py input.pdf -n 4 --bleed 6 --padding 20 --cut-marks

# Custom output path
python make_planche.py input.pdf -n 4 -o custom-output.pdf
```

Outputs: `input-booklet-<N>.pdf` in same directory unless `-o` specified.

Options:
* `--bleed <points>`: Extra area pulled from page edges (default 0). Specify in PDF points (72 pt = 1 inch).
* `--padding <points>`: Margin around the whole imposed layout on the sheet.
* `--cut-marks`: Draw simple corner trim marks around the bleed rectangle of each logical page (only N=4,8 currently).
* `--landscape`: Force rotating pass-through pages for N=2 if source is portrait.
* `-n {2,4,8}`: Imposition scheme.
* `-o <path>`: Custom output file path.

## Web Application

You can run an interactive web UI (FastAPI + vanilla JS) to upload a PDF and pick a scheme (2/4/8).

Run server (after installing requirements):

```bash
python server.py            # default port 4545
python server.py -p 8000    # custom port
python server.py -p 8000 --reload  # with auto-reload (dev)
```
Open: http://localhost:4545/ (or chosen port)

Features:
* Drag & drop or click to choose PDF
* Select scheme 2 / 4 / 8
* Set bleed, padding, and optional cut marks
* Shows progress states (upload, conversion, download)
* Auto-downloads generated PDF
* Generated file deleted from server 10s after creation

API endpoints:
* POST `/api/makepdf` (multipart: file, scheme, bleed, padding, cutmarks[optional])
* GET `/api/download/{file}`
* GET `/health`


## Notes / Assumptions

* All input pages same size (first page used as reference).
* No scaling for N=4 horizontally (each page retains size; sheet doubles width). N=8 scales each logical page to 50% both dimensions to fit 4 per side.
* No margins, creep, trim or registration marks.
* Page orders padded with blanks so that input page count becomes multiple of 4 or 8 as needed.

## Limitations

* Only specific N values (2,4,8) implemented.
* The N=8 pattern is a basic folding layout; verify with a test print before production.

## Future Ideas

* General signature size parameter.
* Automatic rotation detection.
* Margins and fold/trim guides.
* Optional bleed and creep adjustments.
* Support for landscape originals and mixed page sizes.
