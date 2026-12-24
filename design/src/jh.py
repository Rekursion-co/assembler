"""Where the screws of the joints of one drawn item stand. python jh.py machine item"""

import csv, sys, glob

m, it = sys.argv[1:3]
for j in csv.DictReader(open(f'Machines/{m}/joints.csv', encoding='utf-8')):
    if it in (j['name_a'], j['name_b']):
        print(j)
