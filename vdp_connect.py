#!/usr/bin/env python3
"""Minimal Denodo VDP connection helper for this demo.

Everything comes from ``dbt/profiles.yml`` (copy ``dbt/profiles.example.yml``): the
same file dbt reads. It has two targets on the same server, written with dbt's own
keys: ``demo-jdbc`` for this script (JDBC), the default ``target:``, and ``demo-odbc``
for dbt (PostgreSQL wire port). This script reads the default target, or
``DBT_TARGET`` when set, as dbt resolves it. There are no silent defaults: a missing
key is an error that names the key, so the demo never ends up running against a
server you did not mean to target.

The JDBC driver is the official Denodo one (``denodo-vdp-jdbcdriver.jar``). It is not
redistributed here: download it from your Denodo installation or the Denodo support site
and point ``jdbc_jar`` at it.
"""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
PROFILES_DIR = os.path.join(ROOT, "dbt")
PROFILES_FILE = os.path.join(PROFILES_DIR, "profiles.yml")
JDBC_DRIVER = "com.denodo.vdp.jdbc.Driver"

# Keys of the JDBC target this demo reads (dbt gets --target demo-odbc).
REQUIRED = ("host", "port", "username", "password", "jdbc_jar", "demo_users_password")


def load_profile(path=PROFILES_FILE):
    """The JDBC target of the `denodo` profile; fail loudly on a missing file, target or key."""
    import yaml
    if not os.path.isfile(path):
        sys.exit(f"Missing {path}\nCopy dbt/profiles.example.yml to dbt/profiles.yml and fill it in.")
    with open(path, encoding="utf-8") as f:
        profile = (yaml.safe_load(f) or {}).get("denodo") or {}
    outputs = profile.get("outputs") or {}
    target = os.environ.get("DBT_TARGET") or profile.get("target")
    if target not in outputs:
        sys.exit(f"{path}: no target {target!r} in profile 'denodo' "
                 f"(targets: {', '.join(outputs) or 'none'})")
    cfg = outputs[target]
    missing = [k for k in REQUIRED if cfg.get(k) in (None, "")]
    if missing:
        sys.exit(f"{path} [{target}] is incomplete, missing: {', '.join(missing)}")
    jar = str(cfg["jdbc_jar"])
    if not os.path.isabs(jar):
        jar = os.path.join(ROOT, jar)
    if not os.path.isfile(jar):
        sys.exit(f"JDBC driver not found: {jar}\n"
                 "Copy denodo-vdp-jdbcdriver.jar from your Denodo installation "
                 "(<DENODO_HOME>/tools/client-drivers/jdbc/) and set jdbc_jar.")
    return {**{k: str(cfg[k]) for k in REQUIRED}, "jdbc_jar": jar, "target": target,
            "marketplace_url": cfg.get("marketplace_url"), "mcp_server_dir": cfg.get("mcp_server_dir")}


ENV = load_profile()


def load_marketplace_url():
    """`marketplace_url` of the same target. Only `run_demo.py --context` needs it."""
    url = ENV.get("marketplace_url")
    if not url:
        sys.exit(f"{PROFILES_FILE} [{ENV['target']}]: marketplace_url is missing "
                 "(see dbt/profiles.example.yml)")
    return url


def load_mcp_server_dir():
    """`mcp_server_dir` of the same target. Only `run_demo.py --ask` and `--mcp` need it."""
    path = ENV.get("mcp_server_dir")
    if not path:
        sys.exit(f"{PROFILES_FILE} [{ENV['target']}]: mcp_server_dir is missing "
                 "(see dbt/profiles.example.yml)")
    path = path if os.path.isabs(path) else os.path.join(ROOT, path)
    if not os.path.isdir(os.path.join(path, "lib")):
        sys.exit(f"Denodo MCP Server not found: no lib/ folder in {path}")
    return path


def connect(user, password, database):
    """Open a JDBC connection to one virtual database."""
    import jaydebeapi
    url = f"jdbc:vdb://{ENV['host']}:{ENV['port']}/{database}"
    return jaydebeapi.connect(JDBC_DRIVER, url, [user, password], ENV["jdbc_jar"])


def connect_admin(database="admin"):
    return connect(ENV["username"], ENV["password"], database)


def statements(path):
    """Yield the statements of a .vql file: strip `--` comments FIRST (they may contain
    ';'), THEN split on ';'. Safe for these files: no '--' appears inside a literal."""
    with open(path, encoding="utf-8") as f:
        raw = f.read()
    cleaned = []
    for line in raw.splitlines():
        i = line.find("--")
        cleaned.append(line[:i] if i >= 0 else line)
    for chunk in "\n".join(cleaned).split(";"):
        stmt = chunk.strip()
        if stmt:
            yield stmt
