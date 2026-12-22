import re
from calendar import monthrange
from datetime import date, datetime
from io import BytesIO
from os import getenv
from pathlib import Path
from threading import BoundedSemaphore
from time import perf_counter
from warnings import catch_warnings, simplefilter

import cv2
import numpy as np
import pytesseract
from fastapi import HTTPException
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 16_000_000
WORKERS = BoundedSemaphore(2)
DATE = r"(?:\d{4}-\d{2}-\d{2}|\d{1,2}[./-]\d{1,2}[./-]\d{4}|[A-Za-z]{3,9}\.?[ /-]+\d{4}|\d{1,2}[./-](?:\d{4}|\d{2}))(?!\d)"
LABELS = {
    "name": r"^(?:MEDICINE|PRODUCT|NAME)\s*[:.-]?\s*(.+)",
    "manufacturer": r"^(?:MANUFACTURER|MANUFACTURED BY|MFR)\s*[:.-]?\s*(.+)",
    "batch": r"\b(?:BATCH(?:\s+(?:NO|NUMBER))?|B\s*\.\s*NO|LOT(?:\s+NO)?)\s*[:.#-]*\s*([A-Z0-9][A-Z0-9/-]{1,39})",
    "expiry": rf"\b(?:EXP(?:IRY)?(?:\s+DATE)?|USE BEFORE)\s*[:.#-]*\s*({DATE})",
    "manufactured": rf"\b(?:MFG(?:\s+DATE)?|MFD)\s*[:.#-]*\s*({DATE})",
}


def binary():
    custom = getenv("TESSERACT_CMD")
    if custom:
        return custom
    local = Path(__file__).resolve().parents[2] / ".tooling" / "tesseract" / "tesseract.exe"
    return str(local) if local.is_file() else "tesseract"


def normalize_date(text, *, expiry=True):
    text = text.strip()
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            return date.fromisoformat(text).isoformat(), "DAY"
        match = re.fullmatch(r"(\d{1,2})[./-](\d{1,2})[./-](\d{4})", text)
        if match:
            day, month, year = map(int, match.groups())
            if day <= 12 and month <= 12 and day != month:
                return None, "AMBIGUOUS"
            return date(year, month, day).isoformat(), "DAY"
        match = re.fullmatch(r"(\d{1,2})[./-](\d{2}|\d{4})", text)
        if match:
            month, year = map(int, match.groups())
            year += 2000 if year < 100 else 0
        else:
            match = re.fullmatch(r"([A-Za-z]{3,9})\.?[ /-]+(\d{4})", text)
            if not match:
                return None, "INVALID"
            month = datetime.strptime(match[1][:3].title(), "%b").month
            year = int(match[2])
        return date(year, month, monthrange(year, month)[1] if expiry else 1).isoformat(), "MONTH"
    except ValueError:
        return None, "INVALID"


def candidates(lines):
    result = {}
    for field, pattern in LABELS.items():
        hits = [
            (match[1].strip(), confidence)
            for line, confidence in lines
            for match in re.finditer(pattern, line, flags=re.IGNORECASE)
        ]
        unique = list(dict.fromkeys(value for value, _ in hits))
        if not unique:
            result[field] = {"raw": None, "value": None, "confidence": None, "state": "MISSING"}
            continue
        confidence = min((value for _, value in hits if value is not None), default=None)
        precision = None
        parsed = unique[0]
        if field in {"expiry", "manufactured"}:
            parsed, precision = normalize_date(parsed, expiry=field == "expiry")
        state = (
            "CONFLICT"
            if len(unique) > 1
            else precision
            if parsed is None
            else "LOW_CONFIDENCE"
            if confidence is None or confidence < 75
            else "CONFIRM"
        )
        result[field] = {
            "raw": unique[0],
            "candidates": unique,
            "value": parsed if len(unique) == 1 else None,
            "precision": precision,
            "confidence": confidence,
            "state": state,
        }
    return result


def decode(contents, rotation=0):
    if not contents or len(contents) > MAX_BYTES:
        raise HTTPException(413, "Select an image between 1 byte and 8 MB.")
    try:
        with catch_warnings():
            simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(contents), formats=["JPEG", "PNG", "WEBP"]) as original:
                if original.width * original.height > MAX_PIXELS or getattr(original, "n_frames", 1) != 1:
                    raise HTTPException(422, "Select a single-frame image under 16 megapixels.")
                image = ImageOps.exif_transpose(original).convert("RGB")
                return image.rotate(-rotation, expand=True) if rotation else image
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise HTTPException(415, "Select a valid JPEG, PNG or WEBP image.") from None


def scan(image):
    if not WORKERS.acquire(blocking=False):
        raise HTTPException(503, "The local scanner is busy. Try again in a moment.")
    try:
        return extract_text(image)
    finally:
        WORKERS.release()


def extract_text(image):
    start = perf_counter()
    pytesseract.pytesseract.tesseract_cmd = binary()
    gray = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2GRAY)
    if gray.shape[1] < 900:
        scale = min(3, 900 / gray.shape[1])
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    gray = cv2.createCLAHE(clipLimit=2, tileGridSize=(8, 8)).apply(gray)
    gray = cv2.GaussianBlur(gray, (3, 3), 0)
    _, processed = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    try:
        data = pytesseract.image_to_data(
            processed, config="--psm 6", output_type=pytesseract.Output.DICT, timeout=12
        )
    except pytesseract.TesseractNotFoundError:
        raise HTTPException(
            503, "Tesseract is unavailable. Configure TESSERACT_CMD or use manual entry."
        ) from None
    except (RuntimeError, pytesseract.TesseractError):
        raise HTTPException(
            422, "OCR could not complete. Try a clearer image or enter the fields manually."
        ) from None
    grouped = {}
    for idx, word in enumerate(data["text"]):
        if word.strip():
            key = tuple(data[field][idx] for field in ("page_num", "block_num", "par_num", "line_num"))
            grouped.setdefault(key, []).append((word, float(data["conf"][idx])))
    lines = [
        (" ".join(word for word, _ in tokens), min((conf for _, conf in tokens if conf >= 0), default=None))
        for tokens in grouped.values()
    ]
    return {
        "raw": "\n".join(line for line, _ in lines),
        "fields": candidates(lines),
        "milliseconds": round((perf_counter() - start) * 1000, 2),
    }


def versions():
    pytesseract.pytesseract.tesseract_cmd = binary()
    return {
        "tesseract": str(pytesseract.get_tesseract_version()),
        "opencv": cv2.__version__,
        "language": "eng",
        "page_segmentation_mode": 6,
    }


if __name__ == "__main__":
    import shutil

    executable = binary()
    if Path(executable).is_file() or shutil.which(executable):
        print(f"Tesseract: {executable}")
    else:
        print("Tesseract: unavailable. See README.md for setup instructions.")
