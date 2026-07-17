"""
Finance dashboard — SQLite database layer.
"""
import sqlite3
import os
from datetime import datetime, date, timedelta
from typing import Optional

DB_PATH = os.path.join(os.path.dirname(__file__), "finanzas.db")

MONTHS = ["", "Enero","Febrero","Marzo","Abril","Mayo","Junio",
          "Julio","Agosto","Septiembre","Octubre","Noviembre","Diciembre"]


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_conn()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS cuentas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL UNIQUE,
            saldo REAL NOT NULL DEFAULT 0,
            color TEXT NOT NULL DEFAULT '#4A90D9',
            activa INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS gastos_fijos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            monto REAL NOT NULL,
            dia_vencimiento INTEGER NOT NULL,
            categoria TEXT NOT NULL DEFAULT 'Vivienda',
            activo INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS tarjetas_credito (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL UNIQUE,
            limite REAL NOT NULL DEFAULT 0,
            dia_cierre INTEGER NOT NULL,
            dia_pago INTEGER NOT NULL,
            color TEXT NOT NULL DEFAULT '#E74C3C',
            activa INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS transacciones_tc (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tarjeta_id INTEGER NOT NULL REFERENCES tarjetas_credito(id),
            fecha TEXT NOT NULL,
            descripcion TEXT NOT NULL,
            monto REAL NOT NULL,
            categoria TEXT NOT NULL DEFAULT 'Otros',
            cuotas INTEGER NOT NULL DEFAULT 1,
            mes_cierre TEXT NOT NULL,
            es_msi INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS ingresos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fuente TEXT NOT NULL,
            monto REAL NOT NULL,
            fecha TEXT NOT NULL,
            tipo TEXT NOT NULL DEFAULT 'mensual',
            activo INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS transacciones_debito (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cuenta_id INTEGER NOT NULL REFERENCES cuentas(id),
            fecha TEXT NOT NULL,
            descripcion TEXT NOT NULL,
            monto REAL NOT NULL,
            categoria TEXT NOT NULL DEFAULT 'Otros'
        );

        CREATE TABLE IF NOT EXISTS compras_msi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tarjeta_id INTEGER NOT NULL REFERENCES tarjetas_credito(id),
            descripcion TEXT NOT NULL,
            monto_total REAL NOT NULL,
            pago_mensual REAL NOT NULL,
            cuotas_totales INTEGER NOT NULL,
            cuotas_restantes INTEGER NOT NULL,
            mes_inicio TEXT NOT NULL,
            activo INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS prestamos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            descripcion TEXT NOT NULL,
            acreedor TEXT NOT NULL DEFAULT '',
            pago_mensual REAL NOT NULL,
            cuotas_totales INTEGER NOT NULL DEFAULT 0,
            cuotas_restantes INTEGER NOT NULL DEFAULT 0,
            saldo_pendiente REAL NOT NULL DEFAULT 0,
            dia_pago INTEGER NOT NULL DEFAULT 1,
            activo INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS pagos_programados (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            concepto TEXT NOT NULL,
            monto REAL NOT NULL,
            fecha_pago TEXT NOT NULL,
            categoria TEXT NOT NULL DEFAULT 'Tarjetas',
            aplicado INTEGER NOT NULL DEFAULT 0,
            tarjeta_id INTEGER REFERENCES tarjetas_credito(id)
        );
    """)
    conn.commit()
    conn.close()


# ── Helpers ───────────────────────────────────────────────────────────

def mes_actual_str() -> str:
    return date.today().strftime("%Y-%m")


def dia_hoy() -> int:
    return date.today().day


def fecha_hoy() -> str:
    return date.today().isoformat()


def dias_hasta(dia: int) -> int:
    """Días desde hoy hasta el próximo día `dia` del mes."""
    hoy = date.today()
    target = date(hoy.year, hoy.month, dia)
    if target < hoy:
        if hoy.month == 12:
            target = date(hoy.year + 1, 1, dia)
        else:
            target = date(hoy.year, hoy.month + 1, dia)
    return (target - hoy).days


# ── Cash Flow Real ────────────────────────────────────────────────────

def get_efectivo_real() -> float:
    """Suma de todas las cuentas de débito activas."""
    conn = get_conn()
    row = conn.execute("SELECT COALESCE(SUM(saldo), 0) FROM cuentas WHERE activa=1").fetchone()
    conn.close()
    return row[0]


def get_total_pagos_programados() -> float:
    """Suma de pagos próximos (TC + otros) no aplicados aún."""
    conn = get_conn()
    row = conn.execute(
        "SELECT COALESCE(SUM(monto), 0) FROM pagos_programados WHERE aplicado=0"
    ).fetchone()
    conn.close()
    return row[0]


def get_proxima_tarjeta_a_pagar():
    """Devuelve la tarjeta con el próximo pago más cercano y su total,
    INCLUYENDO gastos fijos (hipoteca, carro) como items pagables.
    Usa los pagos programados como fuente de verdad para TC."""
    conn = get_conn()
    rows = conn.execute("""
        SELECT id, nombre, dia_pago, dia_cierre, limite, color
        FROM tarjetas_credito WHERE activa=1
    """).fetchall()
    conn.close()

    result = []
    for t in rows:
        dias = dias_hasta(t["dia_pago"])
        conn2 = get_conn()
        pp = conn2.execute(
            "SELECT id, monto FROM pagos_programados WHERE tarjeta_id=? AND aplicado=0 ORDER BY fecha_pago ASC LIMIT 1",
            (t["id"],)
        ).fetchone()
        conn2.close()
        total_pagar = pp["monto"] if pp else 0.0
        es_pagado = pp is None

        result.append({
            "id": t["id"],
            "tipo": "tarjeta",
            "nombre": t["nombre"],
            "dia_pago": t["dia_pago"],
            "dia_cierre": t["dia_cierre"],
            "dias_para_pago": dias,
            "total_pagar": round(total_pagar, 2),
            "total_gastos": round(total_pagar, 2),
            "total_msi": 0,
            "limite": t["limite"],
            "color": t["color"],
            "pagado": es_pagado,
            "pago_programado_id": pp["id"] if pp else None,
            "icon": "💳",
            "tipo_label": "Tarjeta"
        })

    # Incluir gastos fijos (hipoteca, carro)
    conn3 = get_conn()
    gf_rows = conn3.execute(
        "SELECT id, nombre, monto, dia_vencimiento, categoria FROM gastos_fijos WHERE activo=1 ORDER BY dia_vencimiento"
    ).fetchall()
    conn3.close()

    for gf in gf_rows:
        dias = dias_hasta(gf["dia_vencimiento"])
        result.append({
            "id": gf["id"],
            "tipo": "gasto_fijo",
            "nombre": gf["nombre"],
            "dia_pago": gf["dia_vencimiento"],
            "dia_cierre": None,
            "dias_para_pago": dias,
            "total_pagar": round(gf["monto"], 2),
            "total_gastos": round(gf["monto"], 2),
            "total_msi": 0,
            "limite": 0,
            "color": "#FFB74D",
            "pagado": False,
            "pago_programado_id": None,
            "icon": "🏠",
            "tipo_label": "Gasto Fijo"
        })

    result.sort(key=lambda x: x["dias_para_pago"])
    return result


def calcular_mes_cierre(dia_cierre: int) -> str:
    """Calcula el mes_cierre (YYYY-MM) basado en el día de cierre."""
    hoy = date.today()
    if hoy.day >= dia_cierre:
        return hoy.strftime("%Y-%m")
    else:
        # El cierre fue el mes pasado
        if hoy.month == 1:
            return f"{hoy.year - 1}-12"
        else:
            return f"{hoy.year}-{hoy.month - 1:02d}"


def get_total_msi_por_tarjeta(tarjeta_id: int) -> float:
    """Suma de pagos MSI mensuales activos para una tarjeta."""
    conn = get_conn()
    row = conn.execute(
        "SELECT COALESCE(SUM(pago_mensual), 0) FROM compras_msi "
        "WHERE tarjeta_id=? AND activo=1 AND cuotas_restantes > 0",
        (tarjeta_id,)
    ).fetchone()
    conn.close()
    return row[0]


def get_total_msi_mensual() -> float:
    """Suma de todos los pagos MSI del mes."""
    conn = get_conn()
    row = conn.execute(
        "SELECT COALESCE(SUM(pago_mensual), 0) FROM compras_msi "
        "WHERE activo=1 AND cuotas_restantes > 0"
    ).fetchone()
    conn.close()
    return row[0]


def get_total_prestamos_mensual() -> float:
    conn = get_conn()
    row = conn.execute(
        "SELECT COALESCE(SUM(pago_mensual), 0) FROM prestamos WHERE activo=1 AND cuotas_restantes > 0"
    ).fetchone()
    conn.close()
    return row[0]


def get_compras_msi():
    conn = get_conn()
    rows = conn.execute("""
        SELECT cm.id, tc.nombre as tarjeta, cm.descripcion, cm.monto_total,
               cm.pago_mensual, cm.cuotas_totales, cm.cuotas_restantes, cm.mes_inicio,
               (cm.cuotas_totales - cm.cuotas_restantes) AS cuotas_pagadas,
               (cm.cuotas_totales - cm.cuotas_restantes + 1) AS cuota_actual,
               (cm.pago_mensual * cm.cuotas_restantes) AS saldo_pendiente
        FROM compras_msi cm
        JOIN tarjetas_credito tc ON cm.tarjeta_id = tc.id
        WHERE cm.activo=1 AND cm.cuotas_restantes > 0
        ORDER BY tc.nombre ASC, cm.cuotas_restantes ASC, cm.pago_mensual DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_prestamos():
    conn = get_conn()
    rows = conn.execute("""
        SELECT id, descripcion, acreedor, pago_mensual, cuotas_totales,
               cuotas_restantes, saldo_pendiente, dia_pago
        FROM prestamos WHERE activo=1
        ORDER BY cuotas_restantes ASC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_pagos_programados():
    conn = get_conn()
    rows = conn.execute("""
        SELECT pp.id, pp.concepto, pp.monto, pp.fecha_pago, pp.categoria,
               pp.aplicado, tc.nombre as tarjeta_nombre
        FROM pagos_programados pp
        LEFT JOIN tarjetas_credito tc ON pp.tarjeta_id = tc.id
        WHERE pp.aplicado=0
        ORDER BY pp.fecha_pago ASC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_cashflow_proyeccion(meses: int = 6):
    """Proyección de cash flow para los próximos N meses."""
    efectivo = get_efectivo_real()
    ingreso_mensual = get_ingresos_mensuales()
    gastos_fijos = get_gastos_fijos_totales()
    msi_mensual = get_total_msi_mensual()
    prestamos_mensual = get_total_prestamos_mensual()
    pagos_pendientes = get_total_pagos_programados()

    # Total comprometido del mes = gastos fijos + TC último cierre + MSI + préstamos + pagos programados
    gastos_tc_cierre = 0.0
    conn = get_conn()
    rows = conn.execute("SELECT id, dia_cierre FROM tarjetas_credito WHERE activa=1").fetchall()
    conn.close()
    for t in rows:
        mc = calcular_mes_cierre(t["dia_cierre"])
        gastos_tc_cierre += get_gastos_tarjetas_mes(mc)

    # Total comprometido = gastos fijos + TCs a pagar + MSI próx mes + préstamo próx mes + nuevo periodo
    # Todo lo que ya está comprometido: lo que vence este mes Y lo del siguiente ciclo
    gastos_nuevo_periodo = 0.0
    conn2 = get_conn()
    # El próximo mes de cierre aún no facturado
    row = conn2.execute(
        """
        SELECT COALESCE(SUM(CASE WHEN categoria='Devolucion' THEN 0 ELSE monto END), 0)
        FROM transacciones_tc
        WHERE mes_cierre > ?
        """,
        (mes_actual_str(),)
    ).fetchone()
    conn2.close()
    gastos_nuevo_periodo = row[0]

    estimados_proximo_corte = get_estimados_proximo_corte()
    estimados_proximo_corte_total = sum(e["total_estimado"] for e in estimados_proximo_corte)

    # Total comprometido proyectado sin duplicar:
    # - pagos_pendientes = cortes anteriores oficiales ya congelados
    # - estimados_proximo_corte_total = ciclo actual + MSI/PD que se pagaría en el siguiente vencimiento
    # - gastos_fijos/prestamos = compromisos fuera de TDC
    # No sumamos msi_mensual aparte aquí porque ya vive dentro de cada estimado de TDC.
    total_comprometido = (gastos_fijos + pagos_pendientes
                          + estimados_proximo_corte_total + prestamos_mensual)
    efectivo_libre = efectivo - total_comprometido

    # Para la proyección mensual rápida: usar el compromiso proyectado del siguiente ciclo.
    gasto_mensual_total = gastos_fijos + estimados_proximo_corte_total + prestamos_mensual

    proyeccion = []
    saldo = efectivo_libre
    for i in range(meses):
        saldo = saldo + ingreso_mensual - gasto_mensual_total
        proyeccion.append({
            "mes": i,
            "mes_nombre": (date.today().replace(day=1) + timedelta(days=30 * i)).strftime("%b"),
            "saldo": round(saldo, 2)
        })

    meses_hasta_cero = None
    if gasto_mensual_total > ingreso_mensual:
        quema_mensual = gasto_mensual_total - ingreso_mensual
        if quema_mensual > 0:
            meses_hasta_cero = round(efectivo_libre / quema_mensual, 1)

    return {
        "efectivo_actual": round(efectivo, 2),
        "total_comprometido": round(total_comprometido, 2),
        "efectivo_libre": round(efectivo_libre, 2),
        "ingreso_mensual": round(ingreso_mensual, 2),
        "gastos_fijos_mensual": round(gastos_fijos, 2),
        "gastos_tc_cierre": round(gastos_tc_cierre, 2),
        "msi_mensual": round(msi_mensual, 2),
        "prestamos_mensual": round(prestamos_mensual, 2),
        "gasto_mensual_total": round(gasto_mensual_total, 2),
        "pagos_pendientes": round(pagos_pendientes, 2),
        "gastos_nuevo_periodo": round(gastos_nuevo_periodo, 2),
        "estimados_proximo_corte_total": round(estimados_proximo_corte_total, 2),
        "estimados_proximo_corte": estimados_proximo_corte,
        "superavit_mensual": round(ingreso_mensual - gasto_mensual_total, 2),
        "meses_hasta_cero": meses_hasta_cero,
        "proyeccion": proyeccion
    }


# ── Existing queries ──────────────────────────────────────────────────

def get_ingresos_mensuales() -> float:
    conn = get_conn()
    row = conn.execute(
        "SELECT COALESCE(SUM(monto), 0) FROM ingresos WHERE tipo='mensual' AND activo=1"
    ).fetchone()
    conn.close()
    return row[0]


def get_gastos_fijos_totales() -> float:
    conn = get_conn()
    row = conn.execute(
        "SELECT COALESCE(SUM(monto), 0) FROM gastos_fijos WHERE activo=1"
    ).fetchone()
    conn.close()
    return row[0]


def get_gastos_tarjetas_mes(mes: str) -> float:
    conn = get_conn()
    row = conn.execute(
        """
        SELECT COALESCE(SUM(CASE WHEN categoria='Devolucion' THEN 0 ELSE monto END), 0)
        FROM transacciones_tc
        WHERE mes_cierre = ?
        """,
        (mes,)
    ).fetchone()
    conn.close()
    return row[0]


def get_gastos_tarjetas_mes_por_tarjeta(mes: str, tarjeta_id: int) -> float:
    """Cargos del ciclo abierto por tarjeta, sin restar devoluciones post-corte."""
    conn = get_conn()
    row = conn.execute(
        """
        SELECT COALESCE(SUM(CASE WHEN categoria='Devolucion' THEN 0 ELSE monto END), 0)
        FROM transacciones_tc
        WHERE mes_cierre = ? AND tarjeta_id = ?
        """,
        (mes, tarjeta_id)
    ).fetchone()
    conn.close()
    return row[0]


def _fecha_pago_siguiente_ciclo(dia_pago: int) -> str:
    """Fecha estimada de pago del ciclo actualmente abierto: mes siguiente + día de pago."""
    hoy = date.today()
    year = hoy.year + (1 if hoy.month == 12 else 0)
    month = 1 if hoy.month == 12 else hoy.month + 1
    import calendar
    day = min(dia_pago, calendar.monthrange(year, month)[1])
    return date(year, month, day).isoformat()


def get_estimados_proximo_corte():
    """Estimación de pagos del ciclo abierto por tarjeta.

    Para Banregio replica la fórmula del estado de cuenta:
    Pago = Cargos regulares (sin Cancel MSI, sin dev) + MSI/PD capital + intereses + IVA
    """
    mes = mes_actual_str()
    conn = get_conn()
    tarjetas = conn.execute("""
        SELECT id, nombre, dia_pago, color
        FROM tarjetas_credito
        WHERE activa=1
        ORDER BY dia_pago, nombre
    """).fetchall()
    conn.close()

    estimados = []
    for t in tarjetas:
        # Periodo actual: todos los cargos positivos (incluye MSI, Cancel MSI, PD capital)
        # PERO excluye devoluciones y las lineas de intereses/IVA del PD
        # (porque esos van en msi_pd)
        conn2 = get_conn()
        periodo_actual = conn2.execute("""
            SELECT COALESCE(SUM(monto), 0)
            FROM transacciones_tc
            WHERE tarjeta_id = ? AND mes_cierre = ? AND monto > 0
            AND categoria != 'Devolucion'
            AND descripcion NOT LIKE '%INT. DE%PD%'
            AND descripcion NOT LIKE '%IVA INT%PD%'
            AND (descripcion NOT LIKE '%PD (%' OR descripcion LIKE '%PD (%')
        """, (t["id"], mes)).fetchone()[0]
        conn2.close()

        # MSI/PD: pagos mensuales de la tabla compras_msi
        msi_pd = get_total_msi_por_tarjeta(t["id"])

        # Intereses/IVA del PD (están fuera del periodo_actual, se suman aquí)
        conn3 = get_conn()
        int_iva = conn3.execute("""
            SELECT COALESCE(SUM(monto), 0)
            FROM transacciones_tc
            WHERE tarjeta_id = ? AND mes_cierre = ?
            AND (descripcion LIKE '%INT. DE%PD%' OR descripcion LIKE '%IVA INT%PD%')
            AND monto > 0
        """, (t["id"], mes)).fetchone()[0]
        conn3.close()

        # La fórmula que replica el PDF:
        # Total = (cargos regulares - intereses/IVA en periodo) + MSI/PD + intereses/IVA
        # = cargos_regulares + msi_pd (que ya tiene int/iva incluidos)
        msi_pd_total = round(msi_pd, 2)
        total = round(periodo_actual + msi_pd_total, 2)

        if total <= 0:
            continue
        estimados.append({
            "tarjeta_id": t["id"],
            "tarjeta_nombre": t["nombre"],
            "fecha_pago_estimada": _fecha_pago_siguiente_ciclo(t["dia_pago"]),
            "periodo_actual": round(periodo_actual, 2),
            "msi_pd": msi_pd_total,
            "total_estimado": total,
            "color": t["color"],
            "nota": "Estimado hasta que cierre el estado de cuenta oficial"
        })
    return estimados


def get_desglose_gastos_fijos():
    conn = get_conn()
    rows = conn.execute(
        "SELECT nombre, monto, categoria FROM gastos_fijos WHERE activo=1 ORDER BY monto DESC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_desglose_categorias_tc(mes: str):
    conn = get_conn()
    rows = conn.execute("""
        SELECT categoria, SUM(CASE WHEN categoria='Devolucion' THEN ABS(monto) ELSE monto END) as total
        FROM transacciones_tc
        WHERE mes_cierre = ?
        GROUP BY categoria
        ORDER BY total DESC
    """, (mes,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_cuentas():
    conn = get_conn()
    rows = conn.execute(
        "SELECT id, nombre, saldo, color FROM cuentas WHERE activa=1 ORDER BY saldo DESC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_tarjetas():
    conn = get_conn()
    rows = conn.execute(
        "SELECT id, nombre, limite, dia_cierre, dia_pago, color FROM tarjetas_credito WHERE activa=1"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_gastos_fijos():
    conn = get_conn()
    rows = conn.execute(
        "SELECT id, nombre, monto, dia_vencimiento, categoria FROM gastos_fijos WHERE activo=1 ORDER BY dia_vencimiento"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_ingresos():
    conn = get_conn()
    rows = conn.execute(
        "SELECT id, fuente, monto, fecha, tipo FROM ingresos WHERE activo=1 ORDER BY fecha DESC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_ultimas_transacciones_tc(limite: int = 10):
    conn = get_conn()
    rows = conn.execute("""
        SELECT t.id, tc.nombre as tarjeta, t.fecha, t.descripcion, t.monto, t.categoria, t.mes_cierre
        FROM transacciones_tc t
        JOIN tarjetas_credito tc ON t.tarjeta_id = tc.id
        ORDER BY t.fecha DESC
        LIMIT ?
    """, (limite,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── CRUD ──────────────────────────────────────────────────────────────

def add_ingreso(fuente: str, monto: float, tipo: str = "mensual", fecha: Optional[str] = None):
    if not fecha: fecha = date.today().isoformat()
    conn = get_conn()
    conn.execute("INSERT INTO ingresos (fuente, monto, fecha, tipo) VALUES (?, ?, ?, ?)",
                 (fuente, monto, fecha, tipo))
    conn.commit()
    conn.close()


def add_gasto_fijo(nombre: str, monto: float, dia_vencimiento: int, categoria: str = "Vivienda"):
    conn = get_conn()
    conn.execute("INSERT INTO gastos_fijos (nombre, monto, dia_vencimiento, categoria) VALUES (?, ?, ?, ?)",
                 (nombre, monto, dia_vencimiento, categoria))
    conn.commit()
    conn.close()


def add_cuenta(nombre: str, saldo: float = 0, color: str = "#4A90D9"):
    conn = get_conn()
    conn.execute("INSERT INTO cuentas (nombre, saldo, color) VALUES (?, ?, ?)", (nombre, saldo, color))
    conn.commit()
    conn.close()


def add_tarjeta(nombre: str, limite: float, dia_cierre: int, dia_pago: int, color: str = "#E74C3C"):
    conn = get_conn()
    conn.execute("INSERT INTO tarjetas_credito (nombre, limite, dia_cierre, dia_pago, color) VALUES (?, ?, ?, ?, ?)",
                 (nombre, limite, dia_cierre, dia_pago, color))
    conn.commit()
    conn.close()


def add_transaccion_tc(tarjeta_id: int, fecha: str, descripcion: str, monto: float,
                       categoria: str = "Otros", cuotas: int = 1, mes_cierre: Optional[str] = None,
                       es_msi: int = 0):
    if not mes_cierre: mes_cierre = mes_actual_str()
    conn = get_conn()
    conn.execute(
        "INSERT INTO transacciones_tc (tarjeta_id, fecha, descripcion, monto, categoria, cuotas, mes_cierre, es_msi) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (tarjeta_id, fecha, descripcion, monto, categoria, cuotas, mes_cierre, es_msi))
    conn.commit()
    conn.close()


def add_compra_msi(tarjeta_id: int, descripcion: str, monto_total: float,
                   pago_mensual: float, cuotas_totales: int, cuotas_restantes: int,
                   mes_inicio: Optional[str] = None):
    if not mes_inicio: mes_inicio = mes_actual_str()
    conn = get_conn()
    conn.execute(
        "INSERT INTO compras_msi (tarjeta_id, descripcion, monto_total, pago_mensual, "
        "cuotas_totales, cuotas_restantes, mes_inicio) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (tarjeta_id, descripcion, monto_total, pago_mensual, cuotas_totales, cuotas_restantes, mes_inicio))
    conn.commit()
    conn.close()


def add_prestamo(descripcion: str, acreedor: str, pago_mensual: float,
                 cuotas_totales: int, cuotas_restantes: int,
                 saldo_pendiente: float, dia_pago: int):
    conn = get_conn()
    conn.execute(
        "INSERT INTO prestamos (descripcion, acreedor, pago_mensual, cuotas_totales, "
        "cuotas_restantes, saldo_pendiente, dia_pago) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (descripcion, acreedor, pago_mensual, cuotas_totales, cuotas_restantes, saldo_pendiente, dia_pago))
    conn.commit()
    conn.close()


def add_pago_programado(concepto: str, monto: float, fecha_pago: str,
                        categoria: str = "Tarjetas", tarjeta_id: Optional[int] = None):
    conn = get_conn()
    conn.execute(
        "INSERT INTO pagos_programados (concepto, monto, fecha_pago, categoria, tarjeta_id) "
        "VALUES (?, ?, ?, ?, ?)",
        (concepto, monto, fecha_pago, categoria, tarjeta_id))
    conn.commit()
    conn.close()


def marcar_pagado(tipo: str, item_id: int, monto: float, nombre: str):
    """Marca un pago como pagado desde el botón del dashboard.
    tipo='tarjeta' → marca pago_programado como aplicado + avanza MSI/PD de esa tarjeta
    tipo='gasto_fijo' → registra transaccion_debito (no se 'marca' realmente, se ignora)"""
    from datetime import date
    conn = get_conn()

    if tipo == "tarjeta":
        # Find the pending pago_programado for this tarjeta
        pp = conn.execute(
            "SELECT id FROM pagos_programados WHERE tarjeta_id=? AND aplicado=0 ORDER BY fecha_pago ASC LIMIT 1",
            (item_id,)
        ).fetchone()
        if pp:
            conn.execute("UPDATE pagos_programados SET aplicado=1 WHERE id=?", (pp["id"],))
            # Advance all MSI/PD for this tarjeta
            msi_rows = conn.execute(
                "SELECT id, cuotas_restantes FROM compras_msi WHERE tarjeta_id=? AND activo=1 AND cuotas_restantes > 0",
                (item_id,)
            ).fetchall()
            for m in msi_rows:
                conn.execute("UPDATE compras_msi SET cuotas_restantes=? WHERE id=?",
                             (m["cuotas_restantes"] - 1, m["id"]))
                if m["cuotas_restantes"] - 1 <= 0:
                    conn.execute("UPDATE compras_msi SET activo=0 WHERE id=?", (m["id"],))

    elif tipo == "gasto_fijo":
        # Register a debit transaction (simulate the payment leaving a default account)
        # Use Openbank (id=2) as default payment account
        cuenta_id = 2
        conn.execute("UPDATE cuentas SET saldo = saldo - ? WHERE id=?", (monto, cuenta_id))
        conn.execute(
            "INSERT INTO transacciones_debito (cuenta_id, fecha, descripcion, monto, categoria) "
            "VALUES (?, ?, ?, ?, ?)",
            (cuenta_id, date.today().isoformat(), f"Pago {nombre}", monto, "Gastos Fijos")
        )

    conn.commit()
    conn.close()


# ── Dashboard data (updated) ──────────────────────────────────────────

def get_dashboard_data():
    mes = mes_actual_str()
    ingresos = get_ingresos_mensuales()
    gastos_fijos = get_gastos_fijos_totales()
    gastos_tc = get_gastos_tarjetas_mes(mes)
    total_egresos = gastos_fijos + gastos_tc
    balance = ingresos - total_egresos

    cashflow = get_cashflow_proyeccion()
    tarjetas_pago = get_proxima_tarjeta_a_pagar()

    return {
        "mes": mes,
        "ingresos_totales": round(ingresos, 2),
        "gastos_fijos_totales": round(gastos_fijos, 2),
        "gastos_tarjetas_mes": round(gastos_tc, 2),
        "total_egresos": round(total_egresos, 2),
        "balance_mensual": round(balance, 2),
        "cuentas": get_cuentas(),
        "tarjetas": get_tarjetas(),
        "gastos_fijos": get_gastos_fijos(),
        "ingresos": get_ingresos(),
        "categorias_tc": get_desglose_categorias_tc(mes),
        "ultimas_transacciones": get_ultimas_transacciones_tc(20),
        "desglose_gastos_fijos": get_desglose_gastos_fijos(),
        # Nuevos campos de cash flow real
        "efectivo_real": cashflow["efectivo_actual"],
        "cashflow": cashflow,
        "proximas_tarjetas": tarjetas_pago,
        "compras_msi": get_compras_msi(),
        "prestamos": get_prestamos(),
        "pagos_programados": get_pagos_programados(),
        "estimados_proximo_corte": get_estimados_proximo_corte(),

        # ── Expense breakdown (categorized) ──
        "desglose_gastos": _get_expense_breakdown(),
    }


def _get_expense_breakdown():
    """Return categorized expense breakdown for the dashboard chart."""
    total_ingreso = get_ingresos_mensuales()
    gf_total = get_gastos_fijos_totales()
    msi_total = get_total_msi_mensual()
    prest_total = get_total_prestamos_mensual()

    # Fixed expenses by category
    conn = get_conn()
    gf_rows = conn.execute(
        "SELECT categoria, SUM(monto) as total FROM gastos_fijos WHERE activo=1 GROUP BY categoria"
    ).fetchall()
    gf_cat = {r["categoria"]: round(r["total"], 2) for r in gf_rows}

    # MSI grouped
    msi_rows = conn.execute(
        "SELECT pago_mensual FROM compras_msi WHERE activo=1 AND cuotas_restantes > 0"
    ).fetchall()
    msi_total_calc = round(sum(r["pago_mensual"] for r in msi_rows), 2)

    # Loan monthly
    loan_rows = conn.execute(
        "SELECT pago_mensual FROM prestamos WHERE activo=1 AND cuotas_restantes > 0"
    ).fetchall()
    loan_total = round(sum(r["pago_mensual"] for r in loan_rows), 2)

    # TC variable expenses by category (last full cycle)
    tc_last = conn.execute(
        "SELECT DISTINCT mes_cierre FROM transacciones_tc ORDER BY mes_cierre DESC LIMIT 1"
    ).fetchone()
    tc_cat = {}
    if tc_last:
        rows = conn.execute(
            "SELECT categoria, SUM(CASE WHEN categoria='Devolucion' THEN ABS(monto) ELSE monto END) as total FROM transacciones_tc "
            "WHERE mes_cierre=? GROUP BY categoria ORDER BY total DESC",
            (tc_last[0],)
        ).fetchall()
        tc_cat = {r["categoria"]: round(r["total"], 2) for r in rows}

    conn.close()

    # Build principales (top-level summary)
    gasto_total = gf_total + msi_total_calc + loan_total + sum(tc_cat.values())
    superavit = round(total_ingreso - gasto_total, 2)

    categorias_principales = {
        "Vivienda": round(gf_cat.get("Vivienda", 0), 2),
        "Transporte": round(gf_cat.get("Transporte", 0), 2),
        "Deudas (Préstamo)": loan_total,
        "MSI": msi_total_calc,
    }
    # Add TC categories
    for cat, val in tc_cat.items():
        categorias_principales[cat] = round(val, 2)

    # Top savings recommendations
    recomendaciones = []
    if tc_cat.get("Comida", 0) > 2000:
        recomendaciones.append({
            "area": "Comida fuera",
            "actual": round(tc_cat.get("Comida", 0), 2),
            "potencial": 2000,
            "ahorro_mensual": round(max(0, tc_cat.get("Comida", 0) - 2000), 2),
            "tip": "Reduce Rappi y restaurantes a ~$2,000/mes. Lleva lunch 2-3 veces por semana."
        })
    tc_compras = tc_cat.get("Compras", 0) + tc_cat.get("Tienda", 0)
    if tc_compras > 500:
        recomendaciones.append({
            "area": "Compras online y tiendas",
            "actual": round(tc_compras, 2),
            "potencial": 500,
            "ahorro_mensual": round(max(0, tc_compras - 500), 2),
            "tip": "Espera 48h antes de comprar online. Solo esenciales."
        })
    tc_sub = tc_cat.get("Suscripciones", 0)
    if tc_sub > 200:
        recomendaciones.append({
            "area": "Suscripciones",
            "actual": round(tc_sub, 2),
            "potencial": 200,
            "ahorro_mensual": round(max(0, tc_sub - 200), 2),
            "tip": "Revisa duplicados (Prime, Netflix, ChatGPT, YouTube, Apple). Cancela lo que no uses."
        })

    return {
        "total_ingreso": round(total_ingreso, 2),
        "total_gasto": round(gasto_total, 2),
        "superavit_mensual": superavit,
        "categorias": dict(sorted(categorias_principales.items(), key=lambda x: x[1], reverse=True)),
        "gastos_fijos_cat": gf_cat,
        "gastos_tc_cat": tc_cat,
        "msi_total": msi_total_calc,
        "prestamo_total": loan_total,
        "recomendaciones": recomendaciones,
        "chart_url": "/static/gastos_chart.png"
    }


def get_calendar_projection(days: int = 90) -> dict:
    """
    Proyecta el saldo diario para los próximos `days` días.
    Considera ingresos semanales reales, gastos fijos y pagos programados.

    Importante: el calendario muestra saldo de caja proyectado, no gasto promedio.
    Por eso el día de hoy empieza exactamente en el efectivo real y sólo baja/sube
    cuando existe un evento programado futuro. No descuenta un "promedio diario"
    inventado, porque eso hacía que mañana apareciera menor al efectivo actual sin
    que hubiera un pago real calendarizado.
    """
    from datetime import date, timedelta

    efectivo = get_efectivo_real()
    ingreso_mensual = get_ingresos_mensuales()
    conn_ing = get_conn()
    row_ing = conn_ing.execute(
        "SELECT COALESCE(SUM(monto), 0) FROM ingresos WHERE tipo='semanal' AND activo=1"
    ).fetchone()
    conn_ing.close()
    ingreso_semanal = round(row_ing[0] if row_ing[0] else ingreso_mensual / 4, 2)

    # Gastos fijos (hipoteca día 17, carro día 18)
    gf_rows = get_gastos_fijos()
    gastos_fijos_por_dia = {g["dia_vencimiento"]: g["monto"] for g in gf_rows}

    # Pagos programados (TC): cortes anteriores ya congelados, fuente de verdad.
    pp_rows = get_pagos_programados()
    pagos_tc = {}
    eventos_pago_detalle = {}
    for p in pp_rows:
        if not p["aplicado"]:
            pagos_tc[p["fecha_pago"]] = pagos_tc.get(p["fecha_pago"], 0) + p["monto"]
            eventos_pago_detalle.setdefault(p["fecha_pago"], []).append(
                f"💳 {p.get('tarjeta_nombre') or 'TC'} corte anterior ${p['monto']:,.0f}"
            )

    # Estimados del ciclo actual: se pagarán aprox. el siguiente día de pago
    # de cada tarjeta (ej. Banregio 4 de agosto). Se suman al calendario porque
    # ya son obligaciones esperadas, aunque el estado de cuenta oficial aún no cierre.
    pagos_estimados = {}
    eventos_estimados_detalle = {}
    for e in get_estimados_proximo_corte():
        fecha = e["fecha_pago_estimada"]
        pagos_estimados[fecha] = pagos_estimados.get(fecha, 0) + e["total_estimado"]
        eventos_estimados_detalle.setdefault(fecha, []).append(
            f"💳 Est. {e['tarjeta_nombre']} ${e['total_estimado']:,.0f} "
            f"(saldo ${e['periodo_actual']:,.0f} + MSI/PD ${e['msi_pd']:,.0f})"
        )

    today = date.today()
    saldo = efectivo
    proyeccion = []

    for i in range(days):
        d = today + timedelta(days=i)
        day = d.day
        fecha_str = d.isoformat()
        eventos = []

        # El día 0 representa el efectivo real actual antes de pagos futuros.
        if i > 0:
            # Ingreso semanal real: jueves, según ingreso tipo='semanal'.
            if d.weekday() == 3 and ingreso_semanal:
                saldo += ingreso_semanal
                eventos.append(f"💰 Ingreso semanal ${ingreso_semanal:,.0f}")

            # Gastos fijos
            if day in gastos_fijos_por_dia:
                saldo -= gastos_fijos_por_dia[day]
                nombre = {17: "🏠 Hipoteca", 18: "🚗 Carro"}
                base = nombre.get(day, "📄 Gasto fijo")
                eventos.append(f"{base} ${gastos_fijos_por_dia[day]:,.0f}")

            # Pagos TC programados del corte anterior
            if fecha_str in pagos_tc:
                saldo -= pagos_tc[fecha_str]
                eventos.extend(eventos_pago_detalle.get(fecha_str) or [f"💳 Pago TC ${pagos_tc[fecha_str]:,.0f}"])

            # Pago estimado del próximo corte (ciclo actual + MSI/PD)
            if fecha_str in pagos_estimados:
                saldo -= pagos_estimados[fecha_str]
                eventos.extend(eventos_estimados_detalle.get(fecha_str) or [f"💳 Est. próximo corte ${pagos_estimados[fecha_str]:,.0f}"])

        estado = "green" if saldo > 50000 else ("yellow" if saldo > 20000 else ("orange" if saldo > 5000 else "red"))
        proyeccion.append({
            "fecha": fecha_str,
            "dia": d.strftime("%a").lower(),
            "saldo": round(saldo, 2),
            "estado": estado,
            "eventos": eventos
        })

        # Si el saldo se vuelve muy negativo, detener (quiebra técnica)
        if saldo < -100000:
            break

    return {
        "fecha_inicio": today.isoformat(),
        "dias_proyectados": len(proyeccion),
        "saldo_inicial": round(efectivo, 2),
        "proyeccion": proyeccion
    }


def _get_eventos_dia(d: date, day: int, fecha_str: str,
                     gf_por_dia: dict, pagos_tc: dict,
                     ingreso_semanal: float = 0.0, offset: int = 0,
                     eventos_pago_detalle: dict | None = None,
                     pagos_estimados: dict | None = None,
                     eventos_estimados_detalle: dict | None = None) -> list:
    """Devuelve lista de eventos financieros para un día."""
    eventos = []
    eventos_pago_detalle = eventos_pago_detalle or {}
    pagos_estimados = pagos_estimados or {}
    eventos_estimados_detalle = eventos_estimados_detalle or {}

    if offset > 0 and d.weekday() == 3 and ingreso_semanal:
        eventos.append(f"💰 Ingreso semanal ${ingreso_semanal:,.0f}")
    if day in gf_por_dia:
        nombre = {17: "🏠 Hipoteca", 18: "🚗 Carro"}
        base = nombre.get(day, "📄 Gasto fijo")
        eventos.append(f"{base} ${gf_por_dia[day]:,.0f}")
    if fecha_str in pagos_tc:
        eventos.extend(eventos_pago_detalle.get(fecha_str) or [f"💳 Pago TC ${pagos_tc[fecha_str]:,.0f}"])
    if fecha_str in pagos_estimados:
        eventos.extend(eventos_estimados_detalle.get(fecha_str) or [f"💳 Est. próximo corte ${pagos_estimados[fecha_str]:,.0f}"])
    return eventos
