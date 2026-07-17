"""Test calendar projection API."""
import json, urllib.request
resp = urllib.request.urlopen('http://localhost:5500/api/calendario?dias=10')
d = json.loads(resp.read())
print(f'Dias proyectados: {d["dias_proyectados"]}')
print(f'Saldo inicial: ${d["saldo_inicial"]:,.2f}')
print()
for p in d['proyeccion'][:10]:
    ev = ' | '.join(p['eventos']) if p['eventos'] else '—'
    print(f'{p["fecha"]} | ${p["saldo"]:>8,.2f} | {p["estado"]:6s} | {ev}')
