import pandas as pd
import json

df = pd.read_csv('data/datasets/tanah/latest.csv')
print('=== Dataset Tanah - Kepadatan_Penduduk (2024) ===')
print(f'Unique values: {sorted(df["Kepadatan_Penduduk"].unique())}')
print(f'Min: {df["Kepadatan_Penduduk"].min():,}')
print(f'Max: {df["Kepadatan_Penduduk"].max():,}')
print(f'Mean: {df["Kepadatan_Penduduk"].mean():,.0f}')
print()

print('=== population_data.json ===')
with open('app/static/data/population_data.json', 'r') as f:
    pop = json.load(f)
print(json.dumps(pop, indent=2))
