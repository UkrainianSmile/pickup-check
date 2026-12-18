from asyncio import sleep
from fastapi import FastAPI, HTTPException

app = FastAPI()
data = {"A1": (6, 2), "B2": (1, 2), "C3": (4, 1), "SLOW": (9, 0)}


@app.get("/stock/{sku}")
async def get_stock(sku: str):
    if sku == "SLOW":
        await sleep(3)
    if sku == "FAIL":
        raise HTTPException(status_code=500)
    if sku not in data:
        raise HTTPException(status_code=404)
    physical, reserved = data[sku]
    return {"physical": physical, "reserved": reserved}
