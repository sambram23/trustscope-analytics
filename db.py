"""Database adapter; PostgreSQL primary, SQLite zero-install demo."""
import os
import sqlite3
from pathlib import Path
ROOT = Path(__file__).resolve().parent
def connect(url=None):
    url = url or os.environ.get('DATABASE_URL')
    if url and url.startswith(('postgresql://','postgres://')):
        import psycopg
        return psycopg.connect(url)
    if url and not url.startswith('sqlite:///'):
        raise ValueError('Use postgresql:// or sqlite:/// DATABASE_URL')
    path = url.removeprefix('sqlite:///') if url else str(ROOT/'data/trust_safety.db')
    con=sqlite3.connect(path)
    con.execute('PRAGMA foreign_keys=ON')
    return con

def is_pg(con):
    return con.__class__.__module__.startswith('psycopg')

def execute(con, query, params=()):
    if is_pg(con): query=query.replace('?', '%s')
    return con.execute(query, params)

def initialize(con):
    for name in ['schema.sql','views.sql']:
        sql=(ROOT/'sql'/name).read_text()
        # PG supports CREATE OR REPLACE VIEW; SQLite supports IF NOT EXISTS.
        if is_pg(con): sql=sql.replace('CREATE VIEW IF NOT EXISTS','CREATE OR REPLACE VIEW')
        for stmt in sql.split(';'):
            if stmt.strip(): execute(con,stmt)
    con.commit()

def bulk_insert(con, table, columns, rows):
    if not rows: return
    placeholders=','.join(['%s' if is_pg(con) else '?']*len(columns))
    with_cursor=con.cursor()
    try:
        with_cursor.executemany(f"INSERT INTO {table} ({','.join(columns)}) VALUES ({placeholders})",rows)
    finally: with_cursor.close()
