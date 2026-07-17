"""Add missing June 22 transactions to finanzas DB."""
import sys
sys.path.insert(0, '/home/msotob_/finanzas')
from database import add_transaccion_tc
import sqlite3

# Add DEVOLUCION: STR*AMAZON - refund
add_transaccion_tc(
    tarjeta_id=1,
    fecha='2026-06-22',
    descripcion='DEVOLUCION: STR*AMAZON',
    monto=596.81,
    categoria='Devolucion',
    mes_cierre='2026-07'
)
print('Added: DEVOLUCION: STR*AMAZON +$596.81')

# Add TOTAL PLAY CR - new $440 charge
add_transaccion_tc(
    tarjeta_id=1,
    fecha='2026-06-22',
    descripcion='TOTAL PLAY CR',
    monto=440.00,
    categoria='Servicios',
    mes_cierre='2026-07'
)
print('Added: TOTAL PLAY CR -$440.00')

# Summary
conn = sqlite3.connect('/home/msotob_/finanzas/finanzas.db')
conn.row_factory = sqlite3.Row
row = conn.execute("SELECT COUNT(*) as c, SUM(monto) as t FROM transacciones_tc WHERE mes_cierre='2026-07'").fetchone()
print(f'Cycle 2026-07: {row["c"]} transactions, total ${row["t"]:,.2f}')
conn.close()
