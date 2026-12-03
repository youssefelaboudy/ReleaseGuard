# Security and operating boundary

ReleaseGuard is a single-user synthetic lab. The write API has no authentication and belongs on loopback or a private Codespaces port. The Compose file binds only to loopback. The public deployment contains static replay data. Never supply customer identifiers, credentials or real endpoint content.

The document parser bounds configuration text and rejects duplicate keys, aliases, anchors and explicit tags. SQL statements bind input values. The browser escapes displayed values. Local database and incident files contain experiment history. Back up the SQLite file with SQLite's backup API or stop the process before copying the database and its journal files.

Report a suspected issue privately to the repository owner with a minimal synthetic example. Avoid secrets in tickets or logs.

