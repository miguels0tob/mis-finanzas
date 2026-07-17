#!/usr/bin/env python3
"""Generate expense breakdown chart for Miguel's finances."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

# === Monthly expense breakdown from DB ===

# GASTOS FIJOS + PRESTAMO + MSI (recurring monthly)
categorias_rec = {
    "Hipoteca": 13101.00,
    "Carro": 5052.77,
    "Préstamo Banregio": 3764.78,
}
msi_items = {
    "MSI Comisión Scotia": 1051.34,
    "MSI Home Depot": 859.58,
    "MSI KIA Laguna": 372.62,
    "MSI Amazon (x4)": 918.66,
}
tc_variable = {
    "Comida (restaurantes)": 3800,
    "Gasolina": 1600,
    "Supermercado": 2500,
    "Suscripciones": 500,
    "Tienda/OXXO": 500,
    "Mascotas": 800,
    "Servicios TotalPlay": 650,
    "Compras online": 1500,
    "Hogar/Ferretería": 180,
}

todos = {}
todos.update(categorias_rec)
todos.update(msi_items)
todos.update(tc_variable)
todos = dict(sorted(todos.items(), key=lambda x: x[1], reverse=True))

total = sum(todos.values())

print(f"=== RESUMEN ===")
print(f"Ingreso mensual:    $24,000.00")
print(f"Gasto mensual:      ${total:>8,.2f}")
print(f"Diferencia:         ${24000 - total:>8,.2f}")
print()

# === CHART ===
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(18, 9))
fig.patch.set_facecolor('#1a1a2e')

colors1 = ['#E74C3C','#3498DB','#2ECC71','#F39C12','#9B59B6',
           '#1ABC9C','#E67E22','#34495E','#16A085','#C0392B',
           '#8E44AD','#D35400','#7F8C8D','#27AE60','#2980B9',
           '#F1C40F']

# --- PIE CHART ---
wedges, texts = ax1.pie(
    todos.values(),
    colors=colors1[:len(todos)],
    startangle=90,
    wedgeprops={'edgecolor': '#1a1a2e', 'linewidth': 1.5}
)

legend_labels = [f'{k}:  ${v:>7,.0f}  ({v/total*100:.1f}%)' for k, v in todos.items()]
ax1.legend(wedges, legend_labels, title="Gasto Mensual Total",
           loc='center left', bbox_to_anchor=(-0.35, 0.5),
           fontsize=7.5, title_fontsize=10, facecolor='#16213e', 
           labelcolor='white', edgecolor='#0f3460')

ax1.set_title('¿A DÓNDE SE VA TU DINERO?', fontsize=15, fontweight='bold',
              pad=20, color='white')

# --- BAR CHART (CATEGORÍAS PRINCIPALES) ---
principales = {
    "Vivienda (Hipoteca)": 13101.00,
    "Transporte (Carro + Gasolina)": 6652.77,
    "Deudas (Préstamo + MSIs)": 6966.98,
    "Comida (Rest. + Super)": 6300,
    "Compras Online": 1500,
    "Mascotas": 800,
    "Servicios (TotalPlay)": 650,
    "Suscripciones": 500,
    "Tienda/OXXO": 500,
    "Hogar": 180,
}
cat_names = list(principales.keys())
cat_values = list(principales.values())
cat_pcts = [v/total*100 for v in cat_values]

ax2.set_facecolor('#1a1a2e')
bars = ax2.barh(range(len(cat_names)), cat_values, 
                color=['#E74C3C','#F39C12','#9B59B6','#2ECC71',
                       '#3498DB','#1ABC9C','#E67E22','#34495E',
                       '#7F8C8D','#95A5A6'])

ax2.set_yticks(range(len(cat_names)))
ax2.set_yticklabels(cat_names, fontsize=9, color='white')
ax2.invert_yaxis()

for i, (bar, val, pct) in enumerate(zip(bars, cat_values, cat_pcts)):
    ax2.text(bar.get_width() + 150, bar.get_y() + bar.get_height()/2,
             f'${val:,.0f}  ({pct:.1f}%)',
             va='center', fontsize=9.5, color='white', fontweight='bold')

ax2.set_xlabel('PESOS POR MES', fontsize=11, color='white', fontweight='bold')
ax2.set_title('GASTOS POR CATEGORÍA', fontsize=15, fontweight='bold', color='white')
ax2.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f'${x:,.0f}'))
ax2.tick_params(colors='white')
ax2.spines['bottom'].set_color('#555')
ax2.spines['left'].set_color('#555')
ax2.spines['top'].set_visible(False)
ax2.spines['right'].set_visible(False)
ax2.grid(axis='x', alpha=0.15, color='white')

# Income line
ax2.axvline(x=24000, color='#2ECC71', linestyle='--', linewidth=2, label='Ingreso ($24,000)')
ax2.legend(fontsize=9, facecolor='#16213e', labelcolor='white', edgecolor='#0f3460')

plt.tight_layout()
plt.savefig('/home/msotob_/finanzas/gastos_chart.png', dpi=160, 
            bbox_inches='tight', facecolor='#1a1a2e')
print("Chart saved!")
