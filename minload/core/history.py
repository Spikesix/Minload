import sqlite3
from datetime import datetime, timezone

COLUMNS = ('id', 'title', 'kind', 'status', 'output', 'date', 'source', 'profile', 'detail')


class History:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, title TEXT, kind TEXT, status TEXT, output TEXT, date TEXT)')
        # Older databases predate these columns; add them in place without touching existing rows.
        present = {row[1] for row in self.db.execute('PRAGMA table_info(jobs)')}
        for column in ('source', 'profile', 'detail'):
            if column not in present:
                self.db.execute(f"ALTER TABLE jobs ADD COLUMN {column} TEXT DEFAULT ''")
        self.db.commit()

    def save(self, job):
        payload = job.get('payload') or {}
        source = payload.get('url') or payload.get('source') or job.get('source', '')
        self.db.execute('INSERT OR REPLACE INTO jobs (id,title,kind,status,output,date,source,profile,detail) VALUES (?,?,?,?,?,?,?,?,?)',
                        (job['id'], job['title'], job['kind'], job['status'], job.get('output', ''),
                         datetime.now(timezone.utc).isoformat(timespec='seconds'), source, job.get('profile', ''), job.get('detail', '')))
        self.db.commit()

    def rows(self):
        cursor = self.db.execute('SELECT ' + ','.join(COLUMNS) + ' FROM jobs ORDER BY date DESC, rowid DESC')
        return [{k: (v if v is not None else '') for k, v in zip(COLUMNS, r)} for r in cursor]

    def remove(self, ident):
        self.db.execute('DELETE FROM jobs WHERE id=?', (ident,)); self.db.commit()

    def clear(self):
        self.db.execute('DELETE FROM jobs'); self.db.commit()

    def close(self): self.db.close()
