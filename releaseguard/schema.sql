PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS fleets(id INTEGER PRIMARY KEY, seed INTEGER NOT NULL, size INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS revisions(id TEXT PRIMARY KEY, config TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS endpoints(fleet INTEGER REFERENCES fleets, rank INTEGER, id INTEGER, profile TEXT, revision TEXT REFERENCES revisions, PRIMARY KEY(fleet,rank), UNIQUE(fleet,id));
CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY, fleet INTEGER REFERENCES fleets, token TEXT UNIQUE, manifest TEXT NOT NULL, target TEXT REFERENCES revisions, state TEXT NOT NULL, stage INTEGER DEFAULT 0, windows INTEGER DEFAULT 0, tick INTEGER DEFAULT 0, exposed INTEGER DEFAULT 0, started REAL, rollback_started REAL, finished REAL);
CREATE UNIQUE INDEX IF NOT EXISTS active_fleet ON runs(fleet) WHERE state NOT IN ('healthy','recovered');
CREATE TABLE IF NOT EXISTS assignments(run INTEGER REFERENCES runs, rank INTEGER, prior TEXT REFERENCES revisions, PRIMARY KEY(run,rank));
CREATE TABLE IF NOT EXISTS events(run INTEGER REFERENCES runs, seq INTEGER, kind TEXT, detail TEXT, PRIMARY KEY(run,seq));
PRAGMA user_version=1;

