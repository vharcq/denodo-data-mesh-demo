#!/usr/bin/env python3
"""Deploy, verify, audit or tear down the governed data-mesh demo on a Denodo VDP.

Three responsibilities, three folders, three owners:

    platform/     virtual databases, datasources, base views   -> integration team
    governance/   tags, users, identity mappings, policies       -> federated governance
    dbt/          the views of each data product                 -> the domain teams

This script deploys the first two; the views (and the roles) come from dbt.

    python run_demo.py --all        # everything below, in order
    python run_demo.py              # 1. VQL: platform/ + governance/ (except 8*)
    python run_demo.py --dbt        # 2. dbt build, music -> sales -> analytics
                                    #    (--dbt dbt_sales builds one project)
    python run_demo.py --post       # 3. VQL: governance/8* (user -> role, policies)
    python run_demo.py --verify     # 4. who sees what, per account
    python run_demo.py --context    # 5. AI context of the published views -> Data
                                    #    Marketplace (Denodo 9.6+, `marketplace_url`)

Then ask in plain language, as a sales rep and as a buyer (Denodo MCP Server + the
`claude` command line, no API key; `mcp_server_dir` in dbt/profiles.yml):

    python run_demo.py --ask "What margin did we make on each label?"
    python run_demo.py --mcp        #    keep the MCP Server up, to chat by hand

For the demo by hand (docs/v1/03_demo-script.md), the governance VQL goes through the VQL
Shell of Design Studio, one file at a time:

    python run_demo.py --platform   # platform/ only: databases, sources, base views
    python run_demo.py --render     # build/governance/*.vql, placeholders filled in

Step 3 in two moves, to show what the roles give alone and what the policies add:

    python run_demo.py --roles          # 3a. governance/80: user -> role
    python run_demo.py --policies       # 3b. governance/82+: Global Security Policies
    python run_demo.py --drop-policies  #     back to 3a (the tags stay)

And the day after: a fourth data product (dbt/dbt_finance) that declares no tag and no
policy, and is protected all the same.

    python run_demo.py --add-product    # database + dbt build + who sees what

    python run_demo.py --audit      #    server vs governance/, then server vs each
                                    #    product's YAML (report only)
    python run_demo.py --teardown   #    drop every object of the demo

Step 3 exists because the ROLES are declared in the dbt projects (`vars: denodo:
security:`) and created by `dbt build`: assigning a user to a role, or naming a role in
a policy AUDIENCE, can only happen after the first build.

Re-runnable: datasources, wrappers, base views, tags and policies use CREATE OR REPLACE;
a database, a role or a user that already exists is reported as `skip` and left as is.
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys

import assistant
import marketplace
from vdp_connect import ENV, ROOT, connect, connect_admin, statements

DATA_DIR = os.path.join(ROOT, "data").replace("\\", "/")
DBT_DIR = os.path.join(ROOT, "dbt")
# dbt's target in dbt/profiles.yml (PostgreSQL wire): the default target is the JDBC one.
DBT_TARGET = "demo-odbc"
DBT_PROJECTS = ["dbt_music", "dbt_sales", "dbt_analytics"]   # dependency order
EXTRA_PROJECT = "dbt_finance"                                # built by --add-product only
USERS_PASSWORD = ENV["demo_users_password"]

# Errors that only mean "already there" on a re-run. Anything else is a FAIL.
BENIGN = ("already exist", "duplicate")


# Which VQL files each stage applies, by file name. "base" runs before dbt, the others
# after it: they name roles that only exist once the data products are built.
STAGES = {
    "base": lambda folder, name: not name.startswith("8"),   # platform/ + governance/ 1*-3*
    "platform": lambda folder, name: folder == "platform",   # databases, sources, base views
    "roles": lambda folder, name: name.startswith("80"),     # user -> role
    "policies": lambda folder, name: name.startswith("8") and not name.startswith("80"),
    "post": lambda folder, name: name.startswith("8"),       # roles + policies
}

# Rendered copies of governance/, for the demo by hand in the VQL Shell (git-ignored).
RENDER_DIR = os.path.join(ROOT, "build", "governance")


def vql_files(stage):
    found = (sorted(glob.glob(os.path.join(ROOT, "platform", "*.vql")))
             + sorted(glob.glob(os.path.join(ROOT, "governance", "*.vql"))))
    return [f for f in found
            if STAGES[stage](os.path.basename(os.path.dirname(f)), os.path.basename(f))]


def fill(text):
    """The placeholders: no absolute path and no secret is stored in the repository."""
    return text.replace("@DATA_DIR@", DATA_DIR).replace("@PWD@", USERS_PASSWORD)


def render():
    """Write governance/*.vql with the placeholders filled in, ready to paste into the
    VQL Shell one file at a time. Nothing is executed on the server. Comments are left
    as they are: only the code part of each line is filled."""
    os.makedirs(RENDER_DIR, exist_ok=True)
    for path in sorted(glob.glob(os.path.join(ROOT, "governance", "*.vql"))):
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
        out = []
        for line in lines:
            i = line.find("--")
            out.append(fill(line) if i < 0 else fill(line[:i]) + line[i:])
        dest = os.path.join(RENDER_DIR, os.path.basename(path))
        with open(dest, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"-- Rendered from governance/{os.path.basename(path)} by run_demo.py --render: "
                    "do not edit, do not commit.\n" + "\n".join(out) + "\n")
        print(f"  written {os.path.relpath(dest, ROOT)}")


def deploy(stage="base"):
    failures = 0
    conn = connect_admin(); cur = conn.cursor()
    # Users that already exist are left alone. Denodo answers the same empty message
    # ("Error modifying user password") to a CREATE USER on an existing user and to a
    # password its policy refuses, so the two cases cannot be told apart afterwards.
    cur.execute("LIST USERS")
    existing_users = {str(r[0]).lower() for r in cur.fetchall()}
    for path in vql_files(stage):
        print(f"\n=== {os.path.relpath(path, ROOT)} ===")
        for stmt in statements(path):
            head = " ".join(stmt.split())[:64]
            if stmt.upper().startswith("CONNECT DATABASE"):
                db = stmt.split()[2].strip('"')
                cur.close(); conn.close()
                conn = connect_admin(db); cur = conn.cursor()
                print(f"  -- now in database {db}")
                continue
            if stmt.upper().startswith("CREATE USER "):
                if stmt.split()[2].strip('"').lower() in existing_users:
                    print(f"  skip {head}\n         >> user already exists, password kept")
                    continue
            stmt = fill(stmt)
            try:
                cur.execute(stmt)
                print(f"  ok   {head}")
            except Exception as e:
                msg = str(e).splitlines()[0]
                benign = any(b in msg.lower() for b in BENIGN)
                failures += not benign
                print(f"  {'skip' if benign else 'FAIL'} {head}\n         >> {msg[:140]}")
                if "modifying user password" in msg.lower():
                    print("         >> demo_users_password (dbt/profiles.yml) does not satisfy the server's password policy")
    cur.close(); conn.close()
    print("\n" + "=" * 66)
    print(f"{failures} failure(s)." if failures else "Done, no failure.")
    if stage == "base":
        print("Next: python run_demo.py --dbt   then   python run_demo.py --post")
    elif stage == "platform":
        print("Next, by hand: python run_demo.py --render, then build/governance/*.vql in the VQL Shell")
    print("=" * 66)
    return failures


def dbt(command, projects, stop_on_error=True):
    """Run one dbt command in each project, in the order given. dbt reads its connection
    from dbt/profiles.yml, the same file as this script, target `demo-odbc`."""
    exe = shutil.which("dbt")
    if not exe:
        sys.exit("dbt not found on PATH. pip install dbt-core dbt-denodo (see README).")
    for project in projects:
        if not os.path.isdir(os.path.join(DBT_DIR, project)):
            sys.exit(f"No dbt project named {project} in dbt/. Known: {', '.join(DBT_PROJECTS + [EXTRA_PROJECT])}")
        print(f"\n=== dbt {' '.join(command)}: {project} ===", flush=True)
        rc = subprocess.call([exe] + command + ["--profiles-dir", "..", "--target", DBT_TARGET],
                             cwd=os.path.join(DBT_DIR, project))
        if rc and stop_on_error:
            sys.exit(f"dbt {command[0]} failed for {project} (exit {rc})")


def dbt_build(projects=None):
    dbt(["build"], projects or DBT_PROJECTS)


def audit():
    """Governance side: what runs on the server vs what governance/ declares.

    The counterpart of `dbt run-operation denodo_audit`, which checks the other way
    round (what each data product declares vs the server). Here: the cross-cutting
    objects no dbt project owns (tags, policies).

    Report only: a policy present on the server and absent from the repository may be
    legitimate (set up during an incident). It must be seen, then versioned.
    """
    print("=" * 66 + "\nGOVERNANCE AUDIT: server vs governance/\n" + "=" * 66)
    declared = "\n".join(open(f, encoding="utf-8").read()
                         for f in vql_files("base") + vql_files("post"))
    conn = connect_admin(); cur = conn.cursor()
    findings = []

    def listing(sql):
        try:
            cur.execute(sql)
            return [r[0] for r in cur.fetchall()]
        except Exception as e:
            print(f"  !! {sql}: {str(e).splitlines()[0][:70]}")
            return []

    for kind, sql, pattern in [
        ("POLICY", "LIST GLOBAL_SECURITY_POLICIES", r"GLOBAL_SECURITY_POLICY\s+{name}\b"),
        ("TAG", "LIST TAGS", r"TAG\s+{name}\b"),
    ]:
        for name in listing(sql):
            if not re.search(pattern.format(name=re.escape(name)), declared, re.I):
                findings.append(f"{kind:6} {name}: on the server, not in governance/")

    # a disabled policy is a silent hole: the rule exists and applies to nothing
    for name in listing("LIST GLOBAL_SECURITY_POLICIES"):
        try:
            cur.execute(f'DESC VQL GLOBAL_SECURITY_POLICY "{name}"')
            if re.search(r"ENABLED\s*=\s*FALSE", cur.fetchall()[0][0], re.I):
                findings.append(f"POLICY {name}: DISABLED, the rule exists but does not apply")
        except Exception:
            pass
    cur.close(); conn.close()

    if not findings:
        print("No drift: everything running on the server is declared in governance/.")
    else:
        for f in findings:
            print(f"  {f}")
        print("-" * 66 + f"\n{len(findings)} finding(s). Report only: nothing was modified.")

    if ENV["marketplace_url"]:
        marketplace.audit()

    # The other way round: what each data product declares vs the server.
    cur = connect_admin().cursor()
    cur.execute("LIST DATABASES")
    databases = {str(r[0]).lower() for r in cur.fetchall()}
    extra = [EXTRA_PROJECT] if "chinook_finance" in databases else []
    dbt(["run-operation", "denodo_audit"], DBT_PROJECTS + extra, stop_on_error=False)


def run(user, db, sql, label):
    """Run one query as one account and print what that account gets back."""
    try:
        c = connect_admin(db) if user == "admin" else connect(user, USERS_PASSWORD, db)
        cur = c.cursor(); cur.execute(sql)
        rows = cur.fetchall(); cur.close(); c.close()
        print(f"\n[{user}] {label} ({len(rows)} rows):")
        for r in rows:
            print("   ", tuple(r))
    except Exception as e:
        print(f"\n[{user}] ERROR: {str(e).splitlines()[0]}")


def add_product():
    """The fourth data product. Its project grants three existing roles the right to
    enter and declares nothing else about security: the tags sit on the columns of the
    products it reads, and the policies follow them into the new database."""
    conn = connect_admin(); cur = conn.cursor()
    try:
        cur.execute("CREATE DATABASE chinook_finance"); print("  ok   CREATE DATABASE chinook_finance")
    except Exception as e:
        print(f"  skip CREATE DATABASE chinook_finance  ({str(e).splitlines()[0][:50]})")
    cur.close(); conn.close()
    dbt_build([EXTRA_PROJECT])
    print("\n" + "=" * 66 + "\nTHE NEW PRODUCT: who sees what, with no tag and no policy added\n" + "=" * 66)
    sql = ("SELECT invoice_id, customer_name, email, label_name, cost_price "
           "FROM iv_customer_statement ORDER BY invoice_id, label_name")
    for user, label in [
        ("admin", "everything in clear"),
        ("analyst_bob", "analyst -> e-mail and cost masked"),
        ("rep_alice", "sales rep -> own customers only, e-mail and cost masked"),
        ("support_sarah", "customer support -> e-mail in clear, cost masked"),
        ("buyer_blue", "buyer -> not invited into this product: REFUSED"),
    ]:
        run(user, "chinook_finance", sql, f"iv_customer_statement ({label})")


def verify():
    print("\n" + "=" * 66 + "\nWHO SEES WHAT\n" + "=" * 66)

    cat = "SELECT track_title, label_name, unit_price, cost_price FROM iv_catalog ORDER BY label_name, track_title"
    print("\n----- RULE 1: COST, secure by default (masked except for a buyer, on their own labels) -----")
    run("admin", "chinook_music", cat, "iv_catalog (admin -> everything in clear)")
    run("buyer_blue", "chinook_music", cat, "iv_catalog (Blue Note buyer -> cost on THEIR labels only)")
    run("buyer_red", "chinook_music", cat, "iv_catalog (Motown buyer -> cost on THEIR labels only)")
    run("analyst_bob", "chinook_music", cat, "iv_catalog (analyst -> cost ALWAYS masked)")

    sales = "SELECT invoice_id, customer_name, track_title, label_name, cost_price FROM iv_sales ORDER BY invoice_id"
    print("\n----- Cross-database: the same rule applies through chinook_analytics.iv_sales -----")
    run("buyer_blue", "chinook_analytics", sales, "iv_sales (cost masked outside Blue Note)")

    # revenue - margin = cost: with a single unit sold (Motown), the margin gives the exact
    # purchase cost away. It must be masked wherever the cost is.
    agg = "SELECT label_name, units_sold, revenue, margin FROM agg_sales_by_label ORDER BY label_name"
    print("\n----- Aggregate: the margin must not give a masked cost away -----")
    run("admin", "chinook_analytics", agg, "agg_sales_by_label (admin -> everything in clear)")
    run("buyer_blue", "chinook_analytics", agg, "agg_sales_by_label (buyer -> no margin outside Blue Note)")
    run("analyst_bob", "chinook_analytics", agg, "agg_sales_by_label (analyst -> margin masked)")
    run("support_sarah", "chinook_analytics", agg, "agg_sales_by_label (customer support -> margin masked)")
    # the total of the others = the total minus their own invoices
    run("rep_alice", "chinook_analytics", agg, "agg_sales_by_label (sales rep -> totals over all customers = DENY)")

    inv = "SELECT invoice_id, customer_name, email FROM iv_invoices ORDER BY invoice_id"
    print("\n----- RULE 2: SALES REP, only the invoices of their own customers -----")
    run("admin", "chinook_sales", inv, "iv_invoices")
    run("rep_alice", "chinook_sales", inv, "iv_invoices (Alice's customers: 1, 2)")
    run("rep_ben", "chinook_sales", inv, "iv_invoices (Ben's customer: 3)")

    lines = "SELECT line_id, invoice_id, customer_id, track_id, quantity FROM iv_invoice_line ORDER BY line_id"
    run("rep_alice", "chinook_sales", lines, "iv_invoice_line (no way around: only the lines of Alice's customers)")

    print("\n----- RULE 3: PERSONAL DATA, e-mail masked for everyone except customer support -----")
    run("analyst_bob", "chinook_sales", inv, "iv_invoices (analyst -> e-mail masked)")
    run("rep_alice", "chinook_sales", inv, "iv_invoices (sales rep -> own customers + e-mail masked)")
    run("support_sarah", "chinook_sales", inv, "iv_invoices (customer support -> EXCEPTION, e-mail in clear)")

    det = "SELECT invoice_id, customer_name, cost_price FROM iv_sales ORDER BY invoice_id"
    print("\n----- RULE 4: DENY, the confidential sales detail is forbidden to the analyst -----")
    run("buyer_blue", "chinook_analytics", det, "iv_sales (buyer -> allowed, cost masked)")
    run("analyst_bob", "chinook_analytics", det, "iv_sales (analyst -> DENY = privilege error)")

    raw = "SELECT track_id, track_title, cost_price FROM bv_track ORDER BY track_id"
    print("\n----- STAGING ISOLATION: no consumer can read the raw layer -----")
    run("admin", "chinook_music_staging", raw, "bv_track (admin reads the raw source)")
    run("buyer_blue", "chinook_music_staging", raw, "bv_track directly (buyer -> must be REFUSED)")


DROP_POLICIES = [
    "DROP GLOBAL_SECURITY_POLICY p_cost_default_deny",
    "DROP GLOBAL_SECURITY_POLICY p_buyer_cost_mask",
    "DROP GLOBAL_SECURITY_POLICY p_salesrep_own_customers",
    "DROP GLOBAL_SECURITY_POLICY p_mask_email_pii",
    "DROP GLOBAL_SECURITY_POLICY p_deny_sales_analyst",
    "DROP GLOBAL_SECURITY_POLICY p_deny_totals_salesrep",
]

TEARDOWN = DROP_POLICIES + [
    "DROP TAG class_cost CASCADE", "DROP TAG scope_label CASCADE",
    "DROP TAG scope_customer CASCADE", "DROP TAG class_pii CASCADE",
    "DROP TAG class_confidential CASCADE", "DROP TAG class_all_customers CASCADE",
    "DROP USER buyer_blue", "DROP USER buyer_red", "DROP USER rep_alice",
    "DROP USER rep_ben", "DROP USER analyst_bob", "DROP USER support_sarah",
    "DROP USER dev_global",
    # business and developer roles: created by dbt (vars: denodo: security:)
    "DROP ROLE buyer", "DROP ROLE sales_rep", "DROP ROLE analyst", "DROP ROLE customer_support",
    "DROP ROLE chinook_music_developer", "DROP ROLE chinook_sales_developer",
    "DROP ROLE chinook_analytics_developer", "DROP ROLE chinook_finance_developer",
    # umbrella role: created by governance/30_users.vql
    "DROP ROLE denodo_developer_global", "DROP ROLE data_marketplace_user",
    # consumers first, then gold, then staging (cross-database dependencies)
    "DROP DATABASE chinook_finance", "DROP DATABASE chinook_analytics",
    "DROP DATABASE chinook_sales", "DROP DATABASE chinook_music",
    "DROP DATABASE chinook_sales_staging", "DROP DATABASE chinook_music_staging",
    "DROP DATABASE chinook_security_staging",
]


def drop(title, statements_):
    print("=" * 66 + f"\n{title}\n" + "=" * 66)
    conn = connect_admin(); cur = conn.cursor()
    for sql in statements_:
        try:
            cur.execute(sql); print(f"  ok   {sql}")
        except Exception as e:
            msg = str(e).splitlines()[0].split("SQLException: ", 1)[-1]
            absent = "not found" in msg or "do not exist" in msg
            print(f"  skip {sql}  ({'not there' if absent else msg})")
    cur.close(); conn.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--all", action="store_true", help="deploy + dbt + post + verify + context, in order")
    g.add_argument("--platform", action="store_true", help="platform/ only (databases, sources, base views)")
    g.add_argument("--render", action="store_true",
                   help="write governance/*.vql, placeholders filled, to build/governance/ (nothing executed)")
    g.add_argument("--dbt", nargs="*", metavar="PROJECT", default=None,
                   help="dbt build the three data products, or only the ones named")
    g.add_argument("--post", action="store_true", help="governance/8*: run AFTER the dbt build")
    g.add_argument("--roles", action="store_true", help="governance/80 only: user -> role")
    g.add_argument("--policies", action="store_true", help="governance/82+ only: the policies")
    g.add_argument("--drop-policies", action="store_true", help="drop the policies, keep the rest")
    g.add_argument("--add-product", action="store_true", help="build a fourth data product (finance)")
    g.add_argument("--verify", action="store_true", help="who sees what, per demo account")
    g.add_argument("--context", action="store_true",
                   help="push the AI context declared in dbt/ to the Data Marketplace (Denodo 9.6+)")
    g.add_argument("--ask", metavar="QUESTION",
                   help="ask an AI assistant the same question as several accounts (Denodo MCP Server + claude)")
    g.add_argument("--mcp", action="store_true", help="keep the Denodo MCP Server running, to chat by hand")
    g.add_argument("--audit", action="store_true", help="server vs governance/, then vs each product")
    g.add_argument("--teardown", action="store_true", help="drop every object of the demo")
    ap.add_argument("--as", dest="accounts", nargs="+", metavar="ACCOUNT",
                    help=f"with --ask: the accounts (default: {' '.join(assistant.ACCOUNTS)})")
    ap.add_argument("--no-context", action="store_true", help="with --ask: without the AI context")
    ap.add_argument("--times", type=int, default=1, help="with --ask: how many times (answers vary)")
    ap.add_argument("--model", default="sonnet", help="with --ask: the model of claude (default: sonnet)")
    a = ap.parse_args()
    if a.all:
        if deploy():
            sys.exit(1)      # dbt on a half-deployed platform only hides the cause
        dbt_build()
        if deploy("post"):
            sys.exit(1)
        verify()
        if ENV["marketplace_url"]:
            sys.exit(1 if marketplace.push() else 0)
        print("\nAI context not pushed: no marketplace_url in dbt/profiles.yml.")
    elif a.platform:
        sys.exit(1 if deploy("platform") else 0)
    elif a.render:
        render()
    elif a.dbt is not None:
        dbt_build(a.dbt)
    elif a.post or a.roles or a.policies:
        sys.exit(1 if deploy("post" if a.post else "roles" if a.roles else "policies") else 0)
    elif a.drop_policies:
        drop("Dropping the Global Security Policies (tags and roles stay)", DROP_POLICIES)
    elif a.add_product:
        add_product()
    elif a.verify:
        verify()
    elif a.context:
        sys.exit(1 if marketplace.push() else 0)
    elif a.ask:
        assistant.ask(a.ask, a.accounts, not a.no_context, a.model, a.times)
    elif a.mcp:
        assistant.serve()
    elif a.audit:
        audit()
    elif a.teardown:
        drop("TEARDOWN: dropping every object of the demo", TEARDOWN)
        if ENV["marketplace_url"]:
            marketplace.remove()
    else:
        sys.exit(1 if deploy() else 0)
