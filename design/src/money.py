"""All totals are in US dollars without tax. The rates stand once, in the lines FX of inputs/prices.csv. Prices written in the programs are Australian shop prices: times AUD they are US dollars."""

import csv, pathlib

with open(pathlib.Path(__file__).resolve().parents[1] / 'inputs/prices.csv', encoding='utf-8-sig') as f:
    FX = {r['match']: float(r['price']) for r in csv.DictReader(f) if r['group'] == 'FX'}
AUD = FX['AUD']
