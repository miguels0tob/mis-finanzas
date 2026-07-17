"""
Finance Dashboard — FastAPI backend.
Serve the dashboard + REST API to add data via the app or via me (Hermes).
"""
import os
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional

from database import (
    init_db, get_dashboard_data,
    add_ingreso, add_gasto_fijo, add_cuenta, add_tarjeta, add_transaccion_tc,
    add_compra_msi, add_prestamo, add_pago_programado, marcar_pagado,
    get_cuentas, get_tarjetas, get_gastos_fijos, get_ingresos,
    get_ultimas_transacciones_tc, get_compras_msi, get_prestamos,
    get_pagos_programados, get_cashflow_proyeccion, get_proxima_tarjeta_a_pagar,
    get_calendar_projection,
)

app = FastAPI(title="Mis Finanzas", version="1.0.0")

STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

NO_CACHE_HEADERS = {
    "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
    "Pragma": "no-cache",
    "Expires": "0",
}

# ── Models ─────────────────────────────────────────────────────────────

class IngresoIn(BaseModel):
    fuente: str
    monto: float
    tipo: str = "mensual"
    fecha: Optional[str] = None

class GastoFijoIn(BaseModel):
    nombre: str
    monto: float
    dia_vencimiento: int
    categoria: str = "Vivienda"

class CuentaIn(BaseModel):
    nombre: str
    saldo: float = 0
    color: str = "#4A90D9"

class TarjetaIn(BaseModel):
    nombre: str
    limite: float
    dia_cierre: int
    dia_pago: int
    color: str = "#E74C3C"

class TransaccionTCIn(BaseModel):
    tarjeta_id: int
    fecha: str
    descripcion: str
    monto: float
    categoria: str = "Otros"
    cuotas: int = 1
    mes_cierre: Optional[str] = None
    es_msi: int = 0

class CompraMSIIn(BaseModel):
    tarjeta_id: int
    descripcion: str
    monto_total: float
    pago_mensual: float
    cuotas_totales: int
    cuotas_restantes: int
    mes_inicio: Optional[str] = None

class PrestamoIn(BaseModel):
    descripcion: str
    acreedor: str = ""
    pago_mensual: float
    cuotas_totales: int = 0
    cuotas_restantes: int = 0
    saldo_pendiente: float = 0
    dia_pago: int = 1

class PagoItemIn(BaseModel):
    tipo: str
    id: int
    monto: float
    nombre: str

class PagoProgramadoIn(BaseModel):
    concepto: str
    monto: float
    fecha_pago: str
    categoria: str = "Tarjetas"
    tarjeta_id: Optional[int] = None


# ── Endpoints ──────────────────────────────────────────────────────────

@app.on_event("startup")
def startup():
    init_db()

@app.get("/")
def index():
    """Sirve el frontend."""
    return FileResponse(STATIC_DIR / "index.html", headers=NO_CACHE_HEADERS)

@app.get("/favicon.svg")
@app.get("/favicon.ico")
def favicon():
    return FileResponse(STATIC_DIR / "favicon.svg", media_type="image/svg+xml", headers=NO_CACHE_HEADERS)

@app.get("/calendar")
@app.get("/calendario")
def calendario_page():
    return FileResponse(STATIC_DIR / "calendario.html", headers=NO_CACHE_HEADERS)

@app.get("/historial")
@app.get("/movimientos")
def historial_page():
    return FileResponse(STATIC_DIR / "historial.html", headers=NO_CACHE_HEADERS)

@app.get("/api/dashboard")
def dashboard():
    """Datos completos del dashboard."""
    return get_dashboard_data()

# ── Ingresos ───────────────────────────────────────────────────────────

@app.get("/api/ingresos")
def list_ingresos():
    return get_ingresos()

@app.post("/api/ingresos")
def create_ingreso(data: IngresoIn):
    add_ingreso(data.fuente, data.monto, data.tipo, data.fecha)
    return {"status": "ok", "message": f"Ingreso '{data.fuente}' agregado"}

# ── Gastos Fijos ────────────────────────────────────────────────────────

@app.get("/api/gastos-fijos")
def list_gastos_fijos():
    return get_gastos_fijos()

@app.post("/api/gastos-fijos")
def create_gasto_fijo(data: GastoFijoIn):
    add_gasto_fijo(data.nombre, data.monto, data.dia_vencimiento, data.categoria)
    return {"status": "ok", "message": f"Gasto fijo '{data.nombre}' agregado"}

# ── Cuentas ─────────────────────────────────────────────────────────────

@app.get("/api/cuentas")
def list_cuentas():
    return get_cuentas()

@app.post("/api/cuentas")
def create_cuenta(data: CuentaIn):
    add_cuenta(data.nombre, data.saldo, data.color)
    return {"status": "ok", "message": f"Cuenta '{data.nombre}' creada"}

# ── Tarjetas ────────────────────────────────────────────────────────────

@app.get("/api/tarjetas")
def list_tarjetas():
    return get_tarjetas()

@app.post("/api/tarjetas")
def create_tarjeta(data: TarjetaIn):
    add_tarjeta(data.nombre, data.limite, data.dia_cierre, data.dia_pago, data.color)
    return {"status": "ok", "message": f"Tarjeta '{data.nombre}' creada"}

# ── Transacciones TC ────────────────────────────────────────────────────

@app.get("/api/transacciones")
def list_transacciones(limite: int = 50):
    return get_ultimas_transacciones_tc(limite)

@app.get("/api/transacciones/todas")
def todas_transacciones():
    return get_ultimas_transacciones_tc(500)

@app.get("/api/historial/completo")
def historial_completo():
    """Unifica TC, ingresos, MSI, prestamos y pagos en una sola linea de tiempo."""
    from datetime import datetime
    tc = get_ultimas_transacciones_tc(500)
    ingresos = get_ingresos()
    msis = get_compras_msi()
    prests = get_prestamos()
    pps = get_pagos_programados()

    eventos = []
    for t in tc:
        eventos.append({"fecha": t["fecha"], "descripcion": t["descripcion"], "monto": t["monto"],
                         "tipo": "gasto_tc", "categoria": t["categoria"], "cuenta": t["tarjeta"],
                         "mes_cierre": t.get("mes_cierre", "")})
    for i in ingresos:
        eventos.append({"fecha": i["fecha"], "descripcion": f'Ingreso: {i["fuente"]}', "monto": i["monto"],
                         "tipo": "ingreso", "categoria": "Ingreso", "cuenta": "Nómina"})
    for m in msis:
        eventos.append({"fecha": m["mes_inicio"][:10] if m["mes_inicio"] else "", "descripcion": f'MSI: {m["descripcion"]}',
                         "monto": m["pago_mensual"], "tipo": "msi", "categoria": "MSI", "cuenta": m["tarjeta"]})
    for p in prests:
        eventos.append({"fecha": "", "descripcion": f'Préstamo: {p["descripcion"]}',
                         "monto": p["pago_mensual"], "tipo": "prestamo", "categoria": "Préstamo", "cuenta": p["acreedor"]})
    for p in pps:
        eventos.append({"fecha": p["fecha_pago"], "descripcion": p["concepto"],
                         "monto": p["monto"], "tipo": "pago_programado", "categoria": "Pago TC", "cuenta": p.get("tarjeta_nombre", "")})

    eventos.sort(key=lambda x: (x["fecha"] or "0000"), reverse=True)
    return eventos

@app.post("/api/transacciones")
def create_transaccion(data: TransaccionTCIn):
    add_transaccion_tc(
        data.tarjeta_id, data.fecha, data.descripcion, data.monto,
        data.categoria, data.cuotas, data.mes_cierre, data.es_msi
    )
    return {"status": "ok", "message": "Transacción agregada"}

# ── Compras MSI ────────────────────────────────────────────────────────

@app.get("/api/compras-msi")
def list_msi():
    return get_compras_msi()

@app.post("/api/compras-msi")
def create_msi(data: CompraMSIIn):
    add_compra_msi(data.tarjeta_id, data.descripcion, data.monto_total,
                   data.pago_mensual, data.cuotas_totales, data.cuotas_restantes,
                   data.mes_inicio)
    return {"status": "ok", "message": f"MSI '{data.descripcion}' agregado"}

# ── Préstamos ──────────────────────────────────────────────────────────

@app.get("/api/prestamos")
def list_prestamos():
    return get_prestamos()

@app.post("/api/prestamos")
def create_prestamo(data: PrestamoIn):
    add_prestamo(data.descripcion, data.acreedor, data.pago_mensual,
                 data.cuotas_totales, data.cuotas_restantes,
                 data.saldo_pendiente, data.dia_pago)
    return {"status": "ok", "message": f"Préstamo '{data.descripcion}' agregado"}

@app.post("/api/marcar-pagado")
def marcar_pagado_endpoint(data: PagoItemIn):
    from datetime import date
    try:
        marcar_pagado(data.tipo, data.id, data.monto, data.nombre)
        return {"status": "ok", "message": f"{data.nombre} marcado como pagado"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

# ── Pagos Programados ──────────────────────────────────────────────────

@app.get("/api/pagos-programados")
def list_pagos():
    return get_pagos_programados()

@app.post("/api/pagos-programados")
def create_pago(data: PagoProgramadoIn):
    add_pago_programado(data.concepto, data.monto, data.fecha_pago,
                        data.categoria, data.tarjeta_id)
    return {"status": "ok", "message": f"Pago '{data.concepto}' programado"}

# ── Cash Flow ──────────────────────────────────────────────────────────

@app.get("/api/cashflow")
def cashflow():
    return get_cashflow_proyeccion()

@app.get("/api/proximas-tarjetas")
def proximas_tarjetas():
    return get_proxima_tarjeta_a_pagar()

@app.get("/api/calendario")
def calendario(dias: int = 90):
    return get_calendar_projection(dias)


# ── Run ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=5500, reload=True)
