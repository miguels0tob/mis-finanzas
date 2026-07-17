"""Calculate total debt - everything Miguel owes right now."""
import sqlite3
from datetime import date, datetime

conn = sqlite3.connect('/home/msotob_/finanzas/finanzas.db')
conn.row_factory = sqlite3.Row

hoy = date.today()

hoy_str = hoy.strftime("%d/%m/%Y")
print(f'💰 DEUDA TOTAL AL {hoy_str}')
print()

# ── 1. Banregio: pago pendiente del corte anterior ──
total = 0
print('=== BANREGIO PLATINO ===')

# Pago programado anterior
pagos = conn.execute("SELECT * FROM pagos_programados WHERE tarjeta_id=1 AND aplicado=0 ORDER BY fecha_pago").fetchall()
for p in pagos:
    total += p['monto']
    dias = (datetime.strptime(p['fecha_pago'], '%Y-%m-%d').date() - hoy).days
    print(f'  Pago corte anterior: ${p["monto"]:,.2f} (vence {p["fecha_pago"]} - en {dias} dias)')

# Deuda del ciclo actual (2026-07)
rows = conn.execute("SELECT * FROM transacciones_tc WHERE mes_cierre='2026-07'").fetchall()
cargos = sum(r['monto'] for r in rows if r['categoria'] != 'Devolucion')
abonos = sum(r['monto'] for r in rows if r['categoria'] == 'Devolucion')
deuda_corte = cargos - abonos
total += deuda_corte
print(f'  Corte actual (2026-07): ${deuda_corte:,.2f} (vence 4-ago)')

# Scotia pago
print()
print('=== SCOTIABANK ===')
sc_pagos = conn.execute("SELECT * FROM pagos_programados WHERE tarjeta_id=2 AND aplicado=0 ORDER BY fecha_pago").fetchall()
for p in sc_pagos:
    total += p['monto']
    dias = (datetime.strptime(p['fecha_pago'], '%Y-%m-%d').date() - hoy).days
    print(f'  Pago pendiente: ${p["monto"]:,.2f} (vence {p["fecha_pago"]} - en {dias} dias)')

# ── 2. MSI mensual ──
print()
print('=== MSI (cuotas pendientes este mes) ===')
msis = conn.execute("""
    SELECT cm.descripcion, cm.pago_mensual, cm.cuotas_restantes,
           tc.nombre as tarjeta
    FROM compras_msi cm
    JOIN tarjetas_credito tc ON cm.tarjeta_id = tc.id
    WHERE cm.activo=1 AND cm.cuotas_restantes > 0
    ORDER BY cm.cuotas_restantes ASC
""").fetchall()
total_msi = 0
for m in msis:
    total_msi += m['pago_mensual']
    print(f'  ${m["pago_mensual"]:>7.2f}/mes  {m["descripcion"][:30]} ({m["tarjeta"]} - {m["cuotas_restantes"]} cuotas restantes)')
total += total_msi
print(f'  {"─"*40}')
print(f'  Total MSI/mes: ${total_msi:,.2f}')

# ── 3. Préstamo ──
print()
print('=== PRESTAMOS ===')
prests = conn.execute("SELECT * FROM prestamos WHERE activo=1 AND cuotas_restantes > 0").fetchall()
for p in prests:
    total += p['pago_mensual']
    print(f'  ${p["pago_mensual"]:>7.2f}/mes  {p["descripcion"]} ({p["acreedor"]} - {p["cuotas_restantes"]} cuotas restantes)')

# ── 4. Gastos fijos (hipoteca + carro) ──
print()
print('=== GASTOS FIJOS DEL MES ===')
gf = conn.execute("SELECT * FROM gastos_fijos WHERE activo=1 ORDER BY dia_vencimiento").fetchall()
total_gf = 0
for g in gf:
    total_gf += g['monto']
    dias = (g['dia_vencimiento'] - hoy.day) % 30
    print(f'  ${g["monto"]:>7.2f}  {g["nombre"]} (vence dia {g["dia_vencimiento"]} - en {dias} dias)')
total += total_gf
print(f'  {"─"*40}')
print(f'  Total gastos fijos/mes: ${total_gf:,.2f}')

# ── TOTAL ──
print()
print(f'  {"═"*45}')
print(f'  💳 DEUDA TOTAL COMPROMETIDA: ${total:,.2f}')
print(f'  {"═"*45}')
print()
print(f'  Ingreso mensual: $24,000')
print(f'  Deuda sin gastos variables TC: ${total - deuda_corte:,.2f}')
print()

# Breakdown
print('  DESGLOSE:')
print(f'    Pago Banregio anterior: ${pagos[0]["monto"]:,.2f}')
print(f'    Corte actual Banregio:  ${deuda_corte:,.2f}')
print(f'    Scotia pendiente:       ${sc_pagos[0]["monto"]:,.2f}' if sc_pagos else '')
print(f'    MSI del mes:            ${total_msi:,.2f}')
print(f'    Préstamo Banregio:      ${prests[0]["pago_mensual"]:,.2f}' if prests else '')
print(f'    Gastos fijos:           ${total_gf:,.2f}')

conn.close()
