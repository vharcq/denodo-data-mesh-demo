#!/usr/bin/env python3
"""Ask a question in plain language as several demo accounts, through the Denodo MCP Server.

    question -> claude (command line) -> Denodo MCP Server -> Denodo, as that account
                                                          -> Data Marketplace (AI context)

Called by `run_demo.py --ask` and `--mcp`. The assistant is Claude Code's command line,
with its own login: no API key. It gets the MCP tools and nothing else (no file, no
shell, no settings or instructions of this PC), and the MCP Server connects to Denodo
with the login of the account: what the assistant may see is decided there, by the roles
and the policies, not by the prompt.

/!\\ The questions and the rows they return are sent to the provider of the language model.
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from vdp_connect import ENV, ROOT, load_marketplace_url, load_mcp_server_dir

ACCOUNTS = ["rep_alice", "buyer_blue"]     # the sales rep, and the person in charge of a label
DATABASES = "chinook_music,chinook_sales,chinook_analytics"
PORT = 8088                                # with the Data Marketplace; +1 without it
BUILD = os.path.join(ROOT, "build", "mcp")  # git-ignored: the files hold a password
SYSTEM_PROMPT = ("You are the data assistant of a music company. Answer the question of a business "
                 "user with the Denodo tools, briefly, in plain words. Read the schema of a view "
                 "before you query it. Give the figures you found, and say what is missing.")


def base_url(context):
    return f"http://127.0.0.1:{PORT if context else PORT + 1}"


def is_up(context):
    try:
        urllib.request.urlopen(base_url(context), timeout=2)
    except urllib.error.HTTPError:
        return True                        # it answers: 401 or 404 is fine
    except OSError:
        return False
    return True


def start_server(context=True):
    """Start the MCP Server on this machine only, with its shipped settings plus ours.
    `context`: metadata read from the Data Marketplace (9.6+), which holds the AI context;
    otherwise from Virtual DataPort, which does not."""
    home = load_mcp_server_dir()
    lib = os.path.join(home, "lib")
    jars = [f for f in os.listdir(lib) if f.startswith("denodo-mcp-server") and f.endswith(".jar")]
    if len(jars) != 1:
        sys.exit(f"{lib}: expected one denodo-mcp-server-*.jar, found {len(jars)}")
    java = shutil.which("java")
    if not java:
        sys.exit("java not found on PATH: the Denodo MCP Server needs it.")
    folder = os.path.join(BUILD, "server-context" if context else "server-no-context")
    os.makedirs(folder, exist_ok=True)
    ours = {
        "server.address": "127.0.0.1",
        "server.port": base_url(context).rsplit(":", 1)[1],
        "vdp.datasource.jdbc-url": f"jdbc:denodo://{ENV['host']}:{ENV['port']}/?noAuth=true",
        "mcp.visibility.databases": DATABASES,
        "dm.enabled": str(context).lower(),
    }
    if context:
        ours["dm.url"] = load_marketplace_url()
    with open(os.path.join(home, "config", "application.properties"), encoding="utf-8") as f:
        shipped = [line for line in f.read().splitlines() if line.split("=")[0].strip() not in ours]
    properties = os.path.join(folder, "application.properties")
    with open(properties, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(shipped + [f"{k}={v}" for k, v in ours.items()]) + "\n")
    log_path = os.path.join(folder, "server.log")
    with open(log_path, "w", encoding="utf-8") as log:
        process = subprocess.Popen(
            [java, "-Xmx1024m", f"-Dpid.file={os.path.join(folder, 'server.pid')}", f"-Dloader.path={lib}",
             "-jar", os.path.join(lib, jars[0]),
             "--spring.config.location=file:" + properties.replace("\\", "/")],
            cwd=folder, stdout=log, stderr=subprocess.STDOUT)
    for _ in range(60):
        if process.poll() is not None:
            break
        if is_up(context):
            return process
        time.sleep(1)
    process.terminate()
    sys.exit(f"The MCP Server did not start, see {log_path}")


def client_config(account, context=True):
    """The MCP configuration of one account for `claude --mcp-config`."""
    os.makedirs(BUILD, exist_ok=True)
    token = base64.b64encode(f"{account}:{ENV['demo_users_password']}".encode()).decode()
    path = os.path.join(BUILD, f"{account}{'' if context else '-no-context'}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"mcpServers": {"denodo": {
            "type": "http", "url": f"{base_url(context)}/chinook_analytics/mcp",
            "headers": {"Authorization": f"Basic {token}"}}}}, f, indent=2)
    return path


def claude_options(config):
    return ["--mcp-config", config, "--strict-mcp-config", "--setting-sources", "",
            "--tools", "", "--allowedTools", "mcp__denodo", "--system-prompt", SYSTEM_PROMPT]


def ask_as(account, question, context, model):
    """(answer, [VQL sent to Denodo])"""
    exe = shutil.which("claude")
    if not exe:
        return "claude not found on PATH (Claude Code command line).", []
    command = [exe, "-p", question, "--model", model, "--no-session-persistence",
               "--output-format", "stream-json", "--verbose"] + claude_options(client_config(account, context))
    try:
        # an empty folder: no CLAUDE.md of this PC gets into the conversation
        with tempfile.TemporaryDirectory() as empty:
            done = subprocess.run(command, cwd=empty, stdin=subprocess.DEVNULL, capture_output=True,
                                  text=True, encoding="utf-8", errors="replace", timeout=300)
    except subprocess.TimeoutExpired:
        return "No answer after 5 minutes.", []
    answer, queries = None, []
    for line in done.stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "result":
            answer = event.get("result")
        elif event.get("type") == "assistant":
            for block in event["message"]["content"]:
                if block.get("type") == "tool_use" and block["name"].endswith("run_vql_query"):
                    queries.append(" ".join(str(block["input"].get("vql_query")).split()))
    return answer or f"claude failed: {(done.stderr or done.stdout)[-400:]}", queries


def ask(question, accounts=None, context=True, model="sonnet", times=1):
    """The same question, as each account, at the same time."""
    started = None if is_up(context) else start_server(context)
    try:
        jobs = [account for account in accounts or ACCOUNTS for _ in range(times)]
        print("=" * 66 + f"\nQUESTION: {question}\n"
              + ("AI context: from the Data Marketplace" if context else "AI context: none (metadata of VDP only)")
              + "\n" + "=" * 66, flush=True)
        with ThreadPoolExecutor(max_workers=4) as pool:
            for account, (answer, queries) in zip(jobs, pool.map(
                    lambda account: ask_as(account, question, context, model), jobs)):
                print(f"\n----- {account} -----")
                for query in queries:
                    print(f"  VQL  {query}")
                print(f"\n{answer}", flush=True)
    finally:
        if started:
            started.terminate()


def serve():
    """Keep the MCP Server running, and print how to open a conversation as each account."""
    if is_up(True):
        sys.exit(f"Something already answers on {base_url(True)}.")
    process = start_server(True)
    print(f"Denodo MCP Server: {base_url(True)}/chinook_analytics/mcp (Ctrl+C to stop)")
    print("In another terminal, a conversation as:")
    for account in ACCOUNTS:
        options = claude_options(client_config(account))
        print(f"\n  {account}\n  claude " + " ".join(f'"{o}"' if o == "" or " " in o else o for o in options))
    try:
        process.wait()
    except KeyboardInterrupt:
        pass
    finally:
        process.terminate()
