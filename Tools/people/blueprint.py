"""Blueprints: a person is a small JSON file that extends another one.

Art/people/blueprints/
    base/person.json        every default
    base/<type>.json        body types and looks to build on (worker, boss, exec, ...)
    species/<name>.json     alien species (the true form under the disguise)
    cast/<Name>.json        the actual characters

A blueprint may say  "extends": "base/worker"  and then only lists what differs. Its "alien" block may name a
"species" to start from in the same way. Nested blocks merge key by key; a value of null removes an inherited block.
"""
import copy
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIR = os.path.join(ROOT, "Art", "people", "blueprints")


def merge(base, over):
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def _read(ref):
    path = os.path.join(DIR, ref + ".json")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def load(ref):
    """ref: "cast/Plimpton", "base/worker", ... -> the fully resolved blueprint (a dict)."""
    d = _read(ref)
    parent = d.pop("extends", None)
    if parent is None and ref != "base/person":
        parent = "base/person"
    if parent:
        d = merge(load(parent), d)
    d.setdefault("name", os.path.basename(ref))
    al = d.get("alien")
    if isinstance(al, dict) and al.get("species") and not al.get("_resolved"):
        sp = _read("species/" + al["species"])
        d["alien"] = merge(sp, al)
        d["alien"]["_resolved"] = True
    return d


def cast():
    """Names of the actual characters (cast/*.json)."""
    return sorted(os.path.splitext(f)[0] for f in os.listdir(os.path.join(DIR, "cast")) if f.endswith(".json"))


def library():
    """Every blueprint that can be extended: base/* and species/*."""
    out = {}
    for sub in ("base", "species"):
        out[sub] = sorted(os.path.splitext(f)[0] for f in os.listdir(os.path.join(DIR, sub)) if f.endswith(".json"))
    return out
