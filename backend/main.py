from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
import json
from pathlib import Path
import re
import calendar

app = FastAPI()
origins = ["http://localhost:3000"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE = Path(__file__).parent
PRED_FILE = BASE / "prediction.json"
MONTHS = [calendar.month_abbr[i] for i in range(1, 13)]  # ['Jan','Feb',...]

def month_name_from_key(key: str):
    if not isinstance(key, str):
        return None
    k = key.strip()
    # YYYY-MM or YYYY/M
    m = re.search(r"(\d{4})[-/](\d{1,2})", k)
    if m:
        mm = int(m.group(2))
        if 1 <= mm <= 12:
            return calendar.month_abbr[mm]
    # numeric like '01' or '1'
    m2 = re.fullmatch(r"0?([1-9]|1[0-2])", k)
    if m2:
        mm = int(m2.group(1))
        return calendar.month_abbr[mm]
    # textual month names
    low = k.lower()
    for i in range(1, 13):
        if low.startswith(calendar.month_name[i].lower()[:3]):
            return calendar.month_abbr[i]
        if low.startswith(calendar.month_name[i].lower()):
            return calendar.month_abbr[i]
    return None

def fill_row_with_months(item_name: str, month_map: dict):
    row = {"item": item_name}
    for m in MONTHS:
        row[m] = None
    for k, v in month_map.items():
        m = month_name_from_key(str(k))
        if m:
            try:
                row[m] = float(v) if v is not None else None
            except:
                row[m] = v
    return row

def normalize_raw(raw):
    rows = []
    if isinstance(raw, dict):
        for item_name, month_map in raw.items():
            if isinstance(month_map, dict):
                rows.append(fill_row_with_months(item_name, month_map))
    elif isinstance(raw, list):
        for elem in raw:
            if not isinstance(elem, dict):
                continue
            if 'item' in elem:
                item_name = elem['item']
                if 'predictions' in elem and isinstance(elem['predictions'], dict):
                    rows.append(fill_row_with_months(item_name, elem['predictions']))
                else:
                    month_map = {k: v for k, v in elem.items() if k != 'item'}
                    rows.append(fill_row_with_months(item_name, month_map))
            elif len(elem) == 1:
                item_name = next(iter(elem.keys()))
                month_map = elem[item_name]
                if isinstance(month_map, dict):
                    rows.append(fill_row_with_months(item_name, month_map))
    return rows

@app.get("/predictions")
async def get_predictions():
    if not PRED_FILE.exists():
        raise HTTPException(status_code=404, detail=f"{PRED_FILE} not found.")
    try:
        raw = json.loads(PRED_FILE.read_text(encoding="utf-8"))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error reading JSON: {e}")
    normalized = normalize_raw(raw)
    return {"months": MONTHS, "predictions": normalized}

@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    try:
        content = await file.read()
        obj = json.loads(content)
        PRED_FILE.write_text(json.dumps(obj, indent=2), encoding="utf-8")
        return {"status": "ok", "saved_to": str(PRED_FILE)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not save file: {e}")
