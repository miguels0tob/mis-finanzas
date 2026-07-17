"""Check cashflow API data."""
import json, urllib.request
resp = urllib.request.urlopen('http://localhost:5500/api/cashflow')
d = json.loads(resp.read())
print(f'Efectivo actual: ${d["efectivo_actual"]:,.2f}')
print(f'Total comprometido: ${d["total_comprometido"]:,.2f}')
print(f'Efectivo libre: ${d["efectivo_libre"]:,.2f}')
print(f'Ingreso: ${d["ingreso_mensual"]:,.2f}')
print(f'Gastos fijos: ${d["gastos_fijos_mensual"]:,.2f}')
print(f'Pagos programados: ${d["pagos_pendientes"]:,.2f}')
print(f'MSI: ${d["msi_mensual"]:,.2f}')
print(f'Prestamo: ${d["prestamos_mensual"]:,.2f}')
print(f'Gastos nuevo periodo: ${d["gastos_nuevo_periodo"]:,.2f}')
print(f'Superavit: ${d["superavit_mensual"]:,.2f}')
