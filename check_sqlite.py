import sqlite3

sqlite_conn = sqlite3.connect('warehouse/healthguard_warehouse.db')
tables = sqlite_conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
print('SQLite tables:', tables)
for t in tables:
    tname = t[0]
    df = sqlite_conn.execute(f'SELECT * FROM {tname}').fetchall()
    print(f'{tname}: {len(df)} rows')