"""Small, process-safe notification inbox; no file/URL supplied by a sender is opened."""
import json
import os
import sqlite3
import stat
import time
from pathlib import Path
from datetime import datetime

def _private_file(dirfd,name,create=False,read_only=False):
    """Only alter permissions on regular, singly linked, user-owned files opened without following links."""
    flags=(os.O_RDONLY if read_only else os.O_RDWR)|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK
    try:fd=os.open(name,flags|(os.O_CREAT if create else 0),0o600,dir_fd=dirfd)
    except FileNotFoundError:return None
    try:
        meta=os.fstat(fd)
        if not stat.S_ISREG(meta.st_mode) or meta.st_uid!=os.getuid() or meta.st_nlink!=1:
            raise PermissionError("O arquivo local não pertence a esta sessão.")
        if stat.S_IMODE(meta.st_mode)!=0o600:os.fchmod(fd,0o600)
        return fd
    except Exception:
        os.close(fd);raise

class Inbox:
    def __init__(self, base=None):
        base=Path(base) if base is not None else (Path.home()/".local/share/vetra")
        private=base/"inbox"
        private.mkdir(mode=0o700,parents=True,exist_ok=True)
        directory=os.open(private,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
        try:
            meta=os.fstat(directory)
            if meta.st_uid!=os.getuid():raise PermissionError("A caixa não pertence a este utilizador.")
            if stat.S_IMODE(meta.st_mode)!=0o700:os.fchmod(directory,0o700)
            for name in ("events.sqlite3","events.sqlite3-wal","events.sqlite3-shm","events.sqlite3-journal"):
                fd=_private_file(directory,name,name=="events.sqlite3")
                if fd is not None:os.close(fd)
            self.db=sqlite3.connect(private/"events.sqlite3",timeout=1.5)
        finally:os.close(directory)
        self.db.row_factory=sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        with self.db:
            self.db.executescript("""
            CREATE TABLE IF NOT EXISTS messages(
              id INTEGER PRIMARY KEY AUTOINCREMENT, app TEXT NOT NULL, summary TEXT NOT NULL,
              body TEXT NOT NULL, stamp REAL NOT NULL, seq INTEGER NOT NULL, unread INTEGER DEFAULT 1,
              owner TEXT DEFAULT '', deadline REAL DEFAULT 0, closed INTEGER DEFAULT 0, transient INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS metadata (k TEXT PRIMARY KEY, v INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS receipts (id INTEGER PRIMARY KEY, reason INTEGER NOT NULL, owner TEXT NOT NULL);
            INSERT OR IGNORE INTO metadata VALUES('seq',0);
            """)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            needs_legacy=self.db.execute("INSERT OR IGNORE INTO metadata VALUES('migrated',1)").rowcount
            # Tighten the legacy archive even if an earlier release already imported it.
            old=None
            parent=os.open(base,os.O_RDONLY|os.O_DIRECTORY|os.O_CLOEXEC)
            try:
                try:old=_private_file(parent,"events.json",read_only=True)
                except OSError:old=None
            finally:os.close(parent)
            legacy=[]
            if old is not None:
                with os.fdopen(old,"rb") as f:
                    if needs_legacy and os.fstat(f.fileno()).st_size<256_000:
                        try:legacy=json.loads(f.read(256_000))
                        except (ValueError,OSError):pass
            if needs_legacy:
                for item in reversed(legacy[:50] if isinstance(legacy,list) else []):
                    if not (isinstance(item,list) and len(item)==2 and all(isinstance(s,str) for s in item)): continue
                    # Legacy records contain only HH:MM; keep them undated instead of inventing a day.
                    self._add("Vetra",item[1],"Registo anterior · "+item[0],0,True,"",0,False)
            self._prune()
    def _add(self,app,title,body,stamp,read,owner,deadline,transient):
        seq=self._bump()
        return self.db.execute("INSERT INTO messages(app,summary,body,stamp,seq,unread,owner,deadline,transient) VALUES(?,?,?,?,?,?,?,?,?)",
            (app[:100],title[:240],body[:3000],stamp,seq,not read,owner,deadline,int(transient))).lastrowid
    def _bump(self):
        self.db.execute("UPDATE metadata SET v=v+1 WHERE k='seq'")
        return self.sequence()
    def sequence(self):
        return self.db.execute("SELECT v FROM metadata WHERE k='seq'").fetchone()[0]
    def _prune(self):
        # Bound history to 120 entries and 30 days. Keep legacy undated rows only within the cap.
        stale=list(self.db.execute("SELECT id FROM messages WHERE stamp>0 AND stamp<? UNION SELECT id FROM (SELECT id FROM messages ORDER BY seq DESC LIMIT -1 OFFSET 120)",(time.time()-30*86400,)))
        for (mid,) in stale: self._remove(mid,1)
    def post(self,app,summary,body="",owner="",replace=0,timeout=-1,transient=False):
        now=time.time()
        deadline=0 if timeout==0 else now+(5000 if timeout<0 else timeout)/1000.
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if replace:
                match=self.db.execute("SELECT id FROM messages WHERE id=? AND owner=? AND closed=0",(replace,owner)).fetchone()
                if not match: raise KeyError(replace)
                self.db.execute("UPDATE messages SET app=?,summary=?,body=?,stamp=?,seq=?,unread=1,deadline=?,transient=? WHERE id=?",
                    (app[:100],summary[:240],body[:3000],now,self._bump(),deadline,int(transient),replace))
                return replace
            mid=self._add(app,summary,body,now,False,owner,deadline,transient)
            self._prune()
            return mid
    def list(self):
        return [dict(r) for r in self.db.execute("SELECT * FROM messages ORDER BY seq DESC")]
    def latest(self):
        r=self.db.execute("SELECT * FROM messages ORDER BY seq DESC LIMIT 1").fetchone()
        return dict(r) if r else None
    def unread(self):
        return self.db.execute("SELECT COUNT(*) FROM messages WHERE unread=1").fetchone()[0]
    def mark(self,mid=None,read=True):
        with self.db:
            if mid is None: self.db.execute("UPDATE messages SET unread=?",(not read,))
            else: self.db.execute("UPDATE messages SET unread=? WHERE id=?",(not read,mid))
    def _remove(self,mid,reason):
        r=self.db.execute("SELECT owner,closed FROM messages WHERE id=?",(mid,)).fetchone()
        if not r: return
        if r["owner"] and not r["closed"]:
            self.db.execute("INSERT OR REPLACE INTO receipts VALUES(?,?,?)",(mid,reason,r["owner"]))
        self.db.execute("DELETE FROM messages WHERE id=?",(mid,))
    def dismiss(self,mid=None,owner=None):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if owner is not None and not self.db.execute("SELECT id FROM messages WHERE id=? AND owner=? AND closed=0",(mid,owner)).fetchone():
                raise KeyError(mid)
            ids=[mid] if mid is not None else [x[0] for x in self.db.execute("SELECT id FROM messages")]
            for i in ids: self._remove(i,3 if owner is not None else 2)
    def expire(self):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            for r in list(self.db.execute("SELECT id,owner,transient FROM messages WHERE closed=0 AND deadline>0 AND deadline<=?",(time.time(),))):
                if r['owner']: self.db.execute("INSERT OR REPLACE INTO receipts VALUES(?,1,?)",(r['id'],r['owner']))
                if r['transient']: self.db.execute("DELETE FROM messages WHERE id=?",(r['id'],))
                else: self.db.execute("UPDATE messages SET closed=1 WHERE id=?",(r['id'],))
    def receipts(self):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            rows=list(self.db.execute("SELECT * FROM receipts"))
            if rows: self.db.execute("DELETE FROM receipts")
        return rows
    def version(self):
        return self.db.execute("PRAGMA data_version").fetchone()[0]

_local=None
def local():
    global _local
    if _local is None: _local=Inbox()
    return _local
