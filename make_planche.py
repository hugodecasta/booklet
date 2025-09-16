#!/usr/bin/env python3
"""
Booklet / planche PDF imposition tool.

Usage:
  python make_planche.py input.pdf -n 4

Creates a new PDF next to the input named: input-booklet-<N>.pdf

Supported N values:
  2 : pass-through (recto/verso normal order)
  4 : classic booklet (2 logical pages per side, 4 per sheet)
  8 : 4 logical pages per side (arranged 2x2) to fold twice then trim

Limitations:
  * Only supports portrait source pages of identical size.
  * Output sheet size for N=2 and N=4 equals original page size (no scaling); for N=4/8 pages are scaled to fit.
  * Simple center alignment, no creep / margins / trim marks.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

from pypdf import PdfReader, PdfWriter, PageObject
from pypdf.generic import NameObject


@dataclass
class SheetSide:
    # list of (page_index or None for blank, (x_scale, y_scale), (tx, ty))
    placements: List[Tuple[int | None, Tuple[float, float], Tuple[float, float]]]


def parse_args():
    p = argparse.ArgumentParser(description="Create booklet/imposed PDF")
    p.add_argument("pdf", type=Path, help="Input PDF path")
    p.add_argument("-n", "--pages-per-sheet", dest="n", type=int, choices=[2, 4, 8], required=True,
                   help="Number of logical pages per physical sheet (2,4,8)")
    p.add_argument("-o", "--output", type=Path, help="Optional explicit output path")
    p.add_argument("--landscape", action="store_true", help="Force landscape output sheet orientation")
    p.add_argument("--bleed", type=float, default=0.0, help="Existing bleed (points) already present on each page; cut marks will indicate trim line inside by this amount")
    p.add_argument("--padding", type=float, default=0.0, help="Extra padding (points) around imposed sheet content")
    p.add_argument("--cut-marks", action="store_true", help="Draw simple cut marks around bleed area")
    return p.parse_args()


def pad_pages(total: int, multiple: int) -> int:
    """Return padded total to be a multiple."""
    if total % multiple == 0:
        return total
    return total + (multiple - total % multiple)


def booklet_order_4(num_pages: int) -> List[int | None]:
    """Return page order list with blanks (None) for 4-page per sheet booklet (2 per side).

    For a booklet, sheets have 4 logical pages each (front/back):
    Front:  last, first
    Back:   second, last-1
    Repeated.
    """
    padded = pad_pages(num_pages, 4)
    order: List[int | None] = []
    left = 0
    right = padded - 1
    while left < right:
        # front side (right page number is left logical page visually when folded)
        order.append(right if right < num_pages else None)
        order.append(left if left < num_pages else None)
        # back side
        order.append((left + 1) if (left + 1) < num_pages else None)
        order.append((right - 1) if (right - 1) < num_pages else None)
        left += 2
        right -= 2
    return order


def booklet_order_8(num_pages: int) -> List[int | None]:
    """Return page order for N=8 with nested booklet grouping.

    Grouping logic (for a 16-page example 1..16):
        Take first 4 (1,2,3,4) and last 4 (13,14,15,16) -> booklet A (outer)
        Remaining 5..12 -> take first 4 (5,6,7,8) and last 4 (9,10,11,12) -> booklet B (inner)

    Each 8-page booklet (indices A0..A7) is laid out on TWO sheet sides (front/back):
        Side 1 (front):  A7, A0 / rA4, rA3
        Side 2 (back) :  A1, A6 / rA2, rA5

    Where rX indicates the page placed in a rotated (180°) bottom quadrant; rotation is handled
    outside this function (we just provide ordering). Quadrants order consumed by impose():
        (TL, TR, BL, BR) sequentially for each side.

    This function returns a linear list of page indices (or None) in groups of 4 representing sides.
    """
    padded = pad_pages(num_pages, 8)
    pages = list(range(num_pages)) + [None] * (padded - num_pages)

    order: List[int | None] = []
    start = 0
    end = padded - 1
    while start < end:
        # form one booklet of 8: first 4 and last 4 from remaining range
        first4 = pages[start:start + 4]
        last4 = pages[end - 3:end + 1]
        # advance pointers
        start += 4
        end -= 4
        booklet = first4 + last4  # [A0..A3, A4..A7]
        # Map into sides according to required pattern
        # A7, A0, A4, A3
        side1 = [booklet[7], booklet[0], booklet[4], booklet[3]]
        # A1, A6, A2, A5
        side2 = [booklet[1], booklet[6], booklet[2], booklet[5]]
        order.extend(side1)
        order.extend(side2)
    return order


def impose(pdf_path: Path, n: int, out_path: Path, force_landscape: bool = False,
           bleed: float = 0.0, padding: float = 0.0, cut_marks: bool = False):
    print(f"Imposing {pdf_path} -> {out_path} (scheme {n}) landscape={force_landscape} bleed={bleed} padding={padding} cut_marks={cut_marks}")
    reader = PdfReader(str(pdf_path))
    num_pages = len(reader.pages)
    first_page = reader.pages[0]
    orig_w = float(first_page.mediabox.width)
    orig_h = float(first_page.mediabox.height)

    writer = PdfWriter()

    if n == 2:
        # pass through (optionally rotate if landscape requested)
        for i in range(num_pages):
            pg = reader.pages[i]
            if force_landscape and orig_h > orig_w:
                pg.rotate(90)
            writer.add_page(pg)
        with out_path.open("wb") as f:
            writer.write(f)
        return

    if n == 4:
        if num_pages % 4 != 0:
            raise ValueError(f"Page count ({num_pages}) must be a multiple of 4 for scheme 4. Add {4 - num_pages % 4} blank page(s) and retry.")
        order = booklet_order_4(num_pages)
        # Each physical sheet side receives 2 logical pages arranged horizontally (landscape sheet)
        sheet_w = orig_w * 2 + 2 * padding
        sheet_h = orig_h + 2 * padding
        if force_landscape:
            # if already landscape, keep; if portrait original, doubling width already landscape
            pass
        # scale is 1:1
        for i in range(0, len(order), 2):
            side = order[i:i + 2]
            page = PageObject.create_blank_page(width=sheet_w, height=sheet_h)
            for slot, idx in enumerate(side):
                if idx is None:
                    continue
                src = reader.pages[idx]
                tx = padding + orig_w * slot
                ty = padding
                page.merge_transformed_page(src, (1, 0, 0, 1, tx, ty))
            if cut_marks:
                # Two-page spread marks (always outward style; helper handles bleed inset)
                _add_two_page_spread_marks(page, padding, padding, orig_w, orig_h, bleed, center_vertical=False, color=(1, 0, 0))
            writer.add_page(page)
        with out_path.open("wb") as f:
            writer.write(f)
        return

    if n == 8:
        if num_pages % 8 != 0:
            raise ValueError(f"Page count ({num_pages}) must be a multiple of 8 for scheme 8. Add {8 - num_pages % 8} blank page(s) or change scheme.")
        order = booklet_order_8(num_pages)
        # 4 logical pages per side arranged 2 columns x 2 rows (no scaling).
        # Sheet is 2x width and 2x height so each quadrant fits an original page size.
        # Bottom row pages are rotated 180° so that after a horizontal fold they read upright.
        sheet_w = orig_w * 2 + 2 * padding
        sheet_h = orig_h * 2 + 2 * padding
        for i in range(0, len(order), 4):
            side = order[i:i + 4]
            page = PageObject.create_blank_page(width=sheet_w, height=sheet_h)
            for slot, idx in enumerate(side):
                if idx is None:
                    continue
                src = reader.pages[idx]
                base_tx = padding
                base_ty = padding
                if slot == 0:  # TL (upright)
                    tx = base_tx + 0
                    ty = base_ty + orig_h
                    page.merge_transformed_page(src, (1, 0, 0, 1, tx, ty))
                elif slot == 1:  # TR (upright)
                    tx = base_tx + orig_w
                    ty = base_ty + orig_h
                    page.merge_transformed_page(src, (1, 0, 0, 1, tx, ty))
                elif slot == 2:  # BL (rotated 180°)
                    # Should align directly under slot 0 (left column)
                    tx = base_tx + 0
                    ty = base_ty + 0
                    page.merge_transformed_page(src, (-1, 0, 0, -1, tx + orig_w, ty + orig_h))
                else:  # slot == 3 BR (rotated 180°)
                    # Should align directly under slot 1 (right column)
                    tx = base_tx + orig_w
                    ty = base_ty + 0
                    page.merge_transformed_page(src, (-1, 0, 0, -1, tx + orig_w, ty + orig_h))
            if cut_marks:
                _add_two_page_spread_marks(page, padding, padding + orig_h, orig_w, orig_h, bleed, center_vertical=True, color=(1, 0, 0))
                _add_two_page_spread_marks(page, padding, padding, orig_w, orig_h, bleed, center_vertical=True, color=(1, 0, 0))
            writer.add_page(page)
        with out_path.open("wb") as f:
            writer.write(f)
        return


def _add_two_page_spread_marks(page: PageObject, origin_x: float, origin_y: float, page_w: float, page_h: float, bleed: float, center_vertical: bool, color: Tuple[float, float, float] = (1, 0, 0)):
    """Add cut marks for a two-page horizontal spread whose left page top-left is (origin_x, origin_y).

    If bleed>0, marks inset by bleed (inward). center_vertical controls adding vertical center ticks at top/bottom.
    Always adds outer corner marks; never draws center vertical full corner; only small ticks.
    """
    spread_w = page_w * 2
    spread_h = page_h
    inward = bleed > 0 and bleed * 2 < spread_h and bleed * 2 < spread_w
    if inward:
        trim_x = origin_x + bleed
        trim_y = origin_y + bleed
        trim_w = spread_w - 2 * bleed
        trim_h = spread_h - 2 * bleed
    else:
        trim_x = origin_x
        trim_y = origin_y
        trim_w = spread_w
        trim_h = spread_h
    # Always use outward-oriented L marks so with bleed they extend into bleed area pointing toward content.
    _draw_cut_marks(page, trim_x, trim_y, trim_w, trim_h, outward=True, color=color,
                    mark_len=20, gap=7)
    if center_vertical:
        mid_x = trim_x + trim_w / 2
        ml = min(12, trim_h / 6)
        from pypdf.generic import DecodedStreamObject, ArrayObject, IndirectObject
        existing = page.get(NameObject("/Contents"))
        cmds = [f"{color[0]} {color[1]} {color[2]} RG", "0.5 w"]
        # Top tick downward
        cmds.append(f"{mid_x} {trim_y + trim_h} m {mid_x} {trim_y + trim_h - ml} l S")
        # Bottom tick upward
        cmds.append(f"{mid_x} {trim_y} m {mid_x} {trim_y + ml} l S")
        data = ("\n".join(cmds) + "\n").encode("utf-8")

        def _extract(obj):
            try:
                if isinstance(obj, IndirectObject):
                    obj = obj.get_object()
                if hasattr(obj, 'get_data'):
                    return obj.get_data()
            except Exception:
                return b""
            return b""
        from pypdf.generic import ArrayObject
        if existing is None:
            new_stream = DecodedStreamObject()
            new_stream.set_data(data)
            page[NameObject("/Contents")] = new_stream
        elif isinstance(existing, ArrayObject):
            buffer = b"".join(_extract(p) + b"\n" for p in existing) + data
            new_stream = DecodedStreamObject()
            new_stream.set_data(buffer)
            page[NameObject("/Contents")] = new_stream
        else:
            buffer = _extract(existing) + b"\n" + data
            new_stream = DecodedStreamObject()
            new_stream.set_data(buffer)
            page[NameObject("/Contents")] = new_stream

    # Fallback (should be unreachable unless new scheme added without handling)
    return


def _draw_cut_marks(page: PageObject, x: float, y: float, w: float, h: float, mark_len: float = 12, mark_thickness: float = 0.75, outward: bool = True, color: Tuple[float, float, float] = (1, 0, 0), gap: float = 3.0):
    """Draw corner cut/trim marks around rectangle (x,y,w,h).

    outward=True  -> marks extend outside rectangle
    outward=False -> marks extend inside rectangle (trim line inside existing bleed)
    """
    lw = mark_thickness
    r, g, b = color
    # Set stroke color (RG) and line width once
    cmds = [f"{r} {g} {b} RG", f"{lw} w"]
    if outward:
        g = gap
        # Top-left (horizontal leftwards, vertical upwards, both offset by gap from corner)
        cmds.append(f"{x - g} {y + h} m {x - g - mark_len} {y + h} l S")  # horizontal
        cmds.append(f"{x} {y + h + g} m {x} {y + h + g + mark_len} l S")  # vertical
        # Top-right
        cmds.append(f"{x + w + g} {y + h} m {x + w + g + mark_len} {y + h} l S")
        cmds.append(f"{x + w} {y + h + g} m {x + w} {y + h + g + mark_len} l S")
        # Bottom-left
        cmds.append(f"{x - g} {y} m {x - g - mark_len} {y} l S")
        cmds.append(f"{x} {y - g} m {x} {y - g - mark_len} l S")
        # Bottom-right
        cmds.append(f"{x + w + g} {y} m {x + w + g + mark_len} {y} l S")
        cmds.append(f"{x + w} {y - g} m {x + w} {y - g - mark_len} l S")
    else:
        # Inward marks (ensure mark length not excessive)
        ml = min(mark_len, w / 3, h / 3)
        # Top-left inward
        cmds.append(f"{x} {y + h} m {x + ml} {y + h} l S")
        cmds.append(f"{x} {y + h} m {x} {y + h - ml} l S")
        # Top-right inward
        cmds.append(f"{x + w} {y + h} m {x + w - ml} {y + h} l S")
        cmds.append(f"{x + w} {y + h} m {x + w} {y + h - ml} l S")
        # Bottom-left inward
        cmds.append(f"{x} {y} m {x + ml} {y} l S")
        cmds.append(f"{x} {y} m {x} {y + ml} l S")
        # Bottom-right inward
        cmds.append(f"{x + w} {y} m {x + w - ml} {y} l S")
        cmds.append(f"{x + w} {y} m {x + w} {y + ml} l S")

    from pypdf.generic import DecodedStreamObject, ArrayObject, IndirectObject

    mark_bytes = ("\n".join(cmds) + "\n").encode("utf-8")
    existing = page.get(NameObject("/Contents"))

    def _extract_bytes(obj) -> bytes:
        try:
            if isinstance(obj, IndirectObject):
                target = obj.get_object()
                if hasattr(target, 'get_data'):
                    return target.get_data()
            if hasattr(obj, 'get_data'):
                return obj.get_data()
        except Exception:
            pass
        return b""

    combined = b""
    if existing is None:
        combined = mark_bytes
    elif isinstance(existing, ArrayObject):
        for part in existing:
            combined += _extract_bytes(part) + b"\n"
        combined += mark_bytes
    else:
        combined = _extract_bytes(existing) + b"\n" + mark_bytes

    new_stream = DecodedStreamObject()
    new_stream.set_data(combined)
    page[NameObject("/Contents")] = new_stream


def main():
    args = parse_args()
    in_path: Path = args.pdf
    if not in_path.exists():
        raise SystemExit(f"Input file not found: {in_path}")
    if args.output:
        out_path = args.output
    else:
        out_path = in_path.with_name(f"{in_path.stem}-booklet-{args.n}.pdf")
    impose(in_path, args.n, out_path, force_landscape=args.landscape, bleed=args.bleed, padding=args.padding, cut_marks=args.cut_marks)
    print(f"Created {out_path}")


if __name__ == "__main__":
    main()
