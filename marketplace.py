#!/usr/bin/env python3
"""Push the AI context of the published views to the Denodo Data Marketplace (9.6+).

Vocabulary: governance/40_ai_context.yml. Values: `config: meta: ai_context:` of each
model in dbt/*/models/marts/_models.yml. Called by `run_demo.py --context`; re-runnable:
what exists is updated, and every value is read back after it is written.
"""
import base64
import glob
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

import yaml

from vdp_connect import ENV, ROOT, load_marketplace_url

VOCABULARY = os.path.join(ROOT, "governance", "40_ai_context.yml")
TIMEOUT = 60   # seconds; the first call after a start of the web container is slow


def load_yaml(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def declared_context(vocabulary):
    """{(database, view): {property key: text}}. An unknown key is fatal: a product
    fills in the vocabulary, it does not extend it."""
    found = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "dbt", "*", "models", "marts", "_models.yml"))):
        project_dir = os.path.dirname(os.path.dirname(os.path.dirname(path)))
        # the published database of a product has the name of its dbt project
        database = load_yaml(os.path.join(project_dir, "dbt_project.yml"))["name"]
        for model in load_yaml(path).get("models") or []:
            context = ((model.get("config") or {}).get("meta") or {}).get("ai_context")
            if not context:
                continue
            unknown = set(context) - set(vocabulary["properties"])
            if unknown:
                sys.exit(f"{os.path.relpath(path, ROOT)}, {model['name']}: {', '.join(sorted(unknown))} "
                         "not in governance/40_ai_context.yml")
            found[(database, model["name"])] = {k: " ".join(str(v).split()) for k, v in context.items()}
    return found


class Marketplace:
    def __init__(self):
        self.base = load_marketplace_url().rstrip("/") + "/public/api"
        token = base64.b64encode(f"{ENV['username']}:{ENV['password']}".encode()).decode()
        self.headers = {"Authorization": f"Basic {token}", "Accept": "application/json",
                        "Content-Type": "application/json"}

    def call(self, method, path, body=None, **query):
        url = self.base + path + ("?" + urllib.parse.urlencode(query) if query else "")
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(url, data=data, headers=self.headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                text = response.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            sys.exit(f"Data Marketplace: {method} {path} -> {e.code} {e.read().decode('utf-8', 'replace')[:300]}")
        except OSError as e:
            sys.exit(f"Data Marketplace not reachable at {self.base}: {e}")
        return json.loads(text) if text.strip() else None

    def synchronize(self):
        """The Data Marketplace only knows the views it has synchronized. Descriptions
        edited by hand in the Data Marketplace are kept."""
        self.call("POST", "/element-management/all/synchronize",
                  {"proceedWithConflicts": "SERVER_WITH_LOCAL_CHANGES"})

    def find_group(self, name):
        groups = self.call("GET", "/property-management/groups")
        return next((g for g in groups if g["name"] == name), None)

    def ensure_group(self, group):
        wanted = {"name": group["name"], "description": group["description"], "descriptionType": "TEXT",
                  "placeToShow": "SPECIFIC_CUSTOM_PROPERTY_TAB", "aiUsageEnabled": True}
        existing = self.find_group(group["name"])
        if existing:
            self.call("PUT", "/property-management/groups", {"id": existing["id"], **wanted})
        else:
            self.call("POST", "/property-management/groups", wanted)
        return self.find_group(group["name"])["id"]

    def properties(self, group_id):
        return {p["name"]: p["id"] for p in self.call("GET", f"/property-management/groups/{group_id}/properties")}

    def ensure_properties(self, group_id, properties):
        """{property key: id in the Data Marketplace}"""
        existing = self.properties(group_id)
        for prop in properties.values():
            wanted = {"name": prop["name"], "description": prop["description"], "descriptionType": "TEXT",
                      "type": "LONG_TEXT", "interpolable": False, "defaultValue": ""}
            if prop["name"] in existing:
                self.call("PUT", "/property-management/properties",
                          {"id": existing[prop["name"]], **wanted}, updateAssignments="false")
            else:
                self.call("POST", f"/property-management/groups/{group_id}/properties", wanted)
        ids = self.properties(group_id)
        return {key: ids[prop["name"]] for key, prop in properties.items()}

    def view(self, database, name):
        return self.call("GET", "/view-details", databaseName=database, viewName=name)

    def groups_of(self, database, name):
        """Ids of the property groups the view already has: assigning is done with a full
        list, so the groups set by someone else have to be sent back too."""
        ids = []
        for group in self.call("GET", "/property-management/groups"):
            elements = self.call("GET", f"/property-management/groups/{group['id']}/elements/VIEWS",
                                 databaseName=database, elementName=name, offset=0, limit=1000)
            if any(self._is(e, database, name) for e in elements or []):
                ids.append(group["id"])
        return ids

    @staticmethod
    def _is(element, database, name):
        names = {str(v).lower() for v in element.values() if isinstance(v, str)}
        return database.lower() in names and name.lower() in names

    def set_values(self, group_id, view_id, values):
        self.call("PUT", "/property-management/elements/views/properties",
                  [{"propertyId": pid, "elementId": view_id, "visualValue": text}
                   for pid, text in values.items()])

    def values(self, group_id, view_id):
        return self.call("GET", f"/property-management/groups/{group_id}/elements/views/{view_id}/properties")


def push():
    """Returns the number of failures."""
    vocabulary = load_yaml(VOCABULARY)
    context = declared_context(vocabulary)
    print("=" * 66 + "\nAI CONTEXT: dbt/*/models/marts/_models.yml -> Data Marketplace\n" + "=" * 66)
    market = Marketplace()
    market.synchronize()
    group_id = market.ensure_group(vocabulary["group"])
    property_ids = market.ensure_properties(group_id, vocabulary["properties"])
    print(f"  ok   property group {vocabulary['group']['name']!r}, included in the AI context")
    failures = 0
    for (database, name), texts in context.items():
        view_id = market.view(database, name).get("id")
        if not view_id:
            print(f"  FAIL {database}.{name}: unknown to the Data Marketplace (not built yet?)")
            failures += 1
            continue
        groups = market.groups_of(database, name)
        if group_id not in groups:
            market.call("POST", f"/property-management/views/{view_id}/groups", groups + [group_id])
        # a property the YAML no longer declares is emptied, as a removed tag is detached
        wanted = {pid: texts.get(key, "") for key, pid in property_ids.items()}
        market.set_values(group_id, view_id, wanted)
        stored = json.dumps(market.values(group_id, view_id), ensure_ascii=False)
        missing = [k for k, text in texts.items() if json.dumps(text, ensure_ascii=False)[1:-1] not in stored]
        failures += bool(missing)
        print(f"  {'FAIL' if missing else 'ok  '} {database}.{name}: "
              + (f"not stored: {', '.join(missing)}" if missing else ", ".join(texts)))
    print(f"{failures} failure(s)." if failures else "Done, no failure.")
    return failures


def audit():
    """The Data Marketplace vs the YAML, report only."""
    vocabulary = load_yaml(VOCABULARY)
    market = Marketplace()
    group = market.find_group(vocabulary["group"]["name"])
    if not group:
        print("  AI context: the property group is not in the Data Marketplace (run --context)")
        return
    findings = [] if group["aiUsage"] != "DISABLED" else ["the group is no longer included in the AI context"]
    for (database, name), texts in declared_context(vocabulary).items():
        view_id = market.view(database, name).get("id")
        stored = json.dumps(market.values(group["id"], view_id), ensure_ascii=False) if view_id else ""
        findings += [f"{database}.{name}: {key} differs from the YAML" for key, text in texts.items()
                     if json.dumps(text, ensure_ascii=False)[1:-1] not in stored]
    for finding in findings:
        print(f"  AI context: {finding}")
    if not findings:
        print("AI context: no drift, the Data Marketplace holds what dbt/ declares.")


def remove():
    """Delete the property group: its values go with it, on every view."""
    market = Marketplace()
    name = load_yaml(VOCABULARY)["group"]["name"]
    group = market.find_group(name)
    if group:
        market.call("DELETE", f"/property-management/groups/{group['id']}")
    print(f"  {'ok  ' if group else 'skip'} property group {name!r}" + ("" if group else "  (not there)"))
