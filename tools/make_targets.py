# -*- coding: utf-8 -*-
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 白丝小猫娘 <whitesocks_crs@outlook.com>

"""No Insure Filter - target list generator.

Read-only analysis of an SPT server install: scans the item template database and
one profile, then writes:

    targets.json   - keys / containers / container contents / secure-container items
    baseline.json  - snapshot of a few audit items (eTG-c, Propital)

Nothing outside --out is modified.

Usage (from the repo root):

    python tools/make_targets.py --spt-dir "D:\\SPT\\SPT_Runtime"
    python tools/make_targets.py --spt-dir "D:\\SPT\\SPT_Runtime" --profile <profileId> --out out

--profile accepts either a profile id (file name without .json) or a full path.
When omitted, the first profile (*.json, excluding globals.json) is used.
"""
import argparse
import collections
import glob
import io
import json
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")


def pick_profile(profiles_dir, wanted):
    if wanted:
        if os.path.exists(wanted):
            return wanted
        cand = os.path.join(profiles_dir, wanted if wanted.endswith(".json") else wanted + ".json")
        if os.path.exists(cand):
            return cand
        sys.exit(f"[x] profile not found: {wanted}")
    found = [p for p in sorted(glob.glob(os.path.join(profiles_dir, "*.json")))
             if os.path.basename(p).lower() != "globals.json"]
    if not found:
        sys.exit(f"[x] no profile json found in {profiles_dir}")
    if len(found) > 1:
        print(f"[i] {len(found)} profiles found, using the first one: {os.path.basename(found[0])}")
        print("    pass --profile <id> to choose another.")
    return found[0]


def main():
    ap = argparse.ArgumentParser(description="Generate insure-targets.json for No Insure Filter")
    ap.add_argument("--spt-dir", required=True, help="path to SPT_Runtime (contains SPT_Data and user)")
    ap.add_argument("--profile", default=None, help="profile id or full path (default: first profile)")
    ap.add_argument("--out", default="out", help="output directory (default: ./out)")
    ap.add_argument("--locale", default=r"SPT_Data\database\locales\global\ch.json",
                    help="locale json used for Chinese names (optional)")
    args = ap.parse_args()

    spt = os.path.abspath(args.spt_dir)
    items_path = os.path.join(spt, r"SPT_Data\database\templates\items.json")
    profiles_dir = os.path.join(spt, "user", "profiles")
    if not os.path.exists(items_path):
        sys.exit(f"[x] items.json not found under {spt}")
    if not os.path.isdir(profiles_dir):
        sys.exit(f"[x] profiles dir not found under {spt}")

    prof_path = pick_profile(profiles_dir, args.profile)
    loc_path = os.path.join(spt, args.locale)
    out_dir = os.path.abspath(args.out)
    os.makedirs(out_dir, exist_ok=True)

    print(f"[i] spt-dir  : {spt}")
    print(f"[i] profile  : {prof_path}")
    print(f"[i] locale   : {loc_path if os.path.exists(loc_path) else '(missing, names fall back to English)'}")
    print(f"[i] out      : {out_dir}")

    with open(items_path, "rb") as f:
        items = json.load(f)
    with open(prof_path, "rb") as f:
        prof = json.load(f)
    try:
        with open(loc_path, "rb") as f:
            loc = json.load(f)
    except Exception:
        loc = {}

    def zh(tpl):
        v = loc.get(tpl + " Name")
        return v if v != tpl else None

    def props(tpl):
        return (items.get(tpl) or {}).get("_props") or {}

    def is_node(tpl):
        t = items.get(tpl)
        return (not t) or t.get("_type") == "Node"

    def grid_cells(tpl):
        """(grid count, total cells) - core evidence of a container."""
        gs = props(tpl).get("Grids") or []
        total = 0
        for g in gs:
            p = g.get("_props") or {}
            total += int(p.get("cellsH") or 0) * int(p.get("cellsV") or 0)
        return len(gs), total

    def is_container(tpl):
        t = items.get(tpl)
        if not t or t.get("_type") == "Node":
            return False
        return grid_cells(tpl)[1] > 0

    name = lambda tpl: (items.get(tpl) or {}).get("_name")
    parent = {k: v.get("_parent") for k, v in items.items()}

    def chain(tpl, limit=40):
        out, cur, n = [], tpl, 0
        while n < limit:
            p = parent.get(cur)
            if not p:
                break
            out.append(p)
            cur = p
            n += 1
        return out

    def entry(tpl):
        e = {"tpl": tpl, "name": name(tpl)}
        z = zh(tpl)
        if z:
            e["nameZh"] = z
        return e

    # ---------- 1) keys ----------
    KEY_NODES = ["543be5e94bdc2df1348b4568", "5c99f98d86f7745c314214b3", "5c164d2286f774194c5e69fa"]
    keys = []
    for k, v in items.items():
        if v.get("_type") == "Node":
            continue
        if any(n in chain(k) for n in KEY_NODES):
            keys.append(k)
    keys.sort()

    # ---------- 2) containers ----------
    containers = sorted(k for k in items if is_container(k))

    # ---------- 3) profile traversal ----------
    pmc = prof["characters"]["pmc"]["Inventory"]
    pit = pmc["items"]
    byid = {i["_id"]: i for i in pit}
    kids = collections.defaultdict(list)
    for i in pit:
        kids[i.get("parentId")].append(i)

    roots = {i["_id"] for i in pit if not i.get("parentId")}
    # virtual/storage roots (equipment slots, stash, sorting table, quest stash, hideout stash)
    storage_roots = roots

    def ancestors(iid):
        out, cur, n = [], byid.get(iid), 0
        while cur and n < 60:
            pid = cur.get("parentId")
            if not pid or pid not in byid:
                break
            out.append(byid[pid])
            cur = byid[pid]
            n += 1
        return out

    def container_chain(iid):
        """outer -> inner container ancestors (storage roots excluded)."""
        ch = []
        for a in reversed(ancestors(iid)):
            if a["_id"] in storage_roots:
                continue
            if is_container(a.get("_tpl")):
                ch.append(a)
        return ch

    cont_items = []
    for i in pit:
        if i["_id"] in storage_roots:
            continue
        c = container_chain(i["_id"])
        if c:
            cont_items.append((i, c))

    agg = {}
    for i, c in cont_items:
        tpl = i.get("_tpl")
        rec = agg.setdefault(tpl, {"tpl": tpl, "name": name(tpl), "nameZh": zh(tpl), "sources": set(), "itemCount": 0})
        rec["sources"].add(c[-1].get("_tpl"))
        rec["itemCount"] += 1

    containerContents = []
    for tpl, rec in agg.items():
        e = {"tpl": tpl, "name": rec["name"]}
        if rec["nameZh"]:
            e["nameZh"] = rec["nameZh"]
        src = []
        for st in sorted(rec["sources"], key=lambda x: (name(x) or "")):
            d = {"tpl": st, "name": name(st)}
            z = zh(st)
            if z:
                d["nameZh"] = z
            src.append(d)
        e["sourceContainer"] = src
        e["itemCount"] = rec["itemCount"]
        containerContents.append(e)
    containerContents.sort(key=lambda e: (e["name"] or "", e["tpl"]))

    # ---------- 4) secured container subtree ----------
    sec = [i for i in pit if i.get("slotId") == "SecuredContainer"]
    assert len(sec) == 1, sec
    sec_item = sec[0]
    sec_items = []

    def walk(node, depth):
        for c in sorted(kids.get(node["_id"], []), key=lambda x: (str(x.get("location")), x["_id"])):
            e = {
                "itemId": c["_id"],
                "tpl": c.get("_tpl"),
                "name": name(c.get("_tpl")),
                "slotId": c.get("slotId"),
                "depth": depth,
                "parentId": c.get("parentId"),
            }
            z = zh(c.get("_tpl"))
            if z:
                e["nameZh"] = z
            if c.get("_tpl") not in items:
                e["inLibrary"] = False
            sec_items.append(e)
            walk(c, depth + 1)

    walk(sec_item, 1)

    # ---------- 5) baseline: eTG-c / Propital ----------
    base_hits = {}
    for k, v in items.items():
        n = str(v.get("_name") or "").lower()
        if "etg" in n or "propital" in n:
            base_hits[k] = v

    # ---------- 6) suspicious entries ----------
    keyish_but_not_key = [
        k for k, v in items.items()
        if v.get("_type") != "Node" and k not in set(keys)
        and ("key" in str(v.get("_name") or "").lower() or "ключ" in str(props(k).get("Name") or "").lower())
    ]
    missing_props = [k for k, v in items.items() if v.get("_type") != "Node" and not v.get("_props")]
    unknown_profile_tpls = collections.Counter(i.get("_tpl") for i in pit if i.get("_tpl") not in items)
    unknown_in_sec = [k for k in unknown_profile_tpls if k in {e["tpl"] for e in sec_items}]

    for lst, nm in [(keys, "keys"), (containers, "containers")]:
        for tpl in lst:
            assert tpl in items, (nm, tpl)
    for e in containerContents:
        assert e["tpl"] in items or e["tpl"] in unknown_profile_tpls, e

    counts = {
        "keys": len(keys),
        "containers": len(containers),
        "containerContents": len(containerContents),
        "secureContainerItems": len(sec_items),
        "secureContainerDirectChildren": sum(1 for e in sec_items if e["depth"] == 1),
        "secureContainerItemInstances": len(cont_items),
        "keyTemplatesAlreadyDisabled": sum(1 for k in keys if props(k).get("InsuranceDisabled") is True),
        "containerTemplatesAlreadyDisabled": sum(1 for k in containers if props(k).get("InsuranceDisabled") is True),
        "profileItems": len(pit),
        "profileItemsWithUnknownTpl": sum(unknown_profile_tpls.values()),
        "unknownTplsInSecureContainer": len(unknown_in_sec),
        "keyishButNotClassified": len(keyish_but_not_key),
        "templatesMissingProps": len(missing_props),
    }

    targets = {
        "keys": [entry(k) for k in keys],
        "containers": [entry(k) for k in containers],
        "containerContents": containerContents,
        "secureContainerItems": sec_items,
        "counts": counts,
        "unresolvedTpls": sorted(unknown_profile_tpls),
    }

    targets_path = os.path.join(out_dir, "targets.json")
    baseline_path = os.path.join(out_dir, "baseline.json")
    with open(targets_path, "w", encoding="utf-8") as f:
        json.dump(targets, f, ensure_ascii=False, indent=1)
    with open(baseline_path, "w", encoding="utf-8") as f:
        json.dump({k: {"_id": v.get("_id"), "_name": v.get("_name"), "_parent": v.get("_parent"),
                       "_props": v.get("_props")} for k, v in base_hits.items()},
                  f, ensure_ascii=False, indent=1)

    # ---------- 7) console summary ----------
    print("== counts ==")
    for k, v in counts.items():
        print(f"  {k}: {v}")
    print("\n== secure container ==")
    print("  host:", sec_item["_id"], sec_item["_tpl"], name(sec_item["_tpl"]), zh(sec_item["_tpl"]))
    for e in sec_items:
        if e["depth"] == 1:
            print("  depth1:", e["itemId"], e["tpl"], e["name"], "|", e.get("nameZh"), "| slot", e["slotId"])
    print("  depth>1 count:", sum(1 for e in sec_items if e["depth"] > 1))
    print("\n== baseline hits ==")
    for k, v in base_hits.items():
        print("  ", k, v.get("_name"), "| props keys:", len((v.get("_props") or {})))
        p = v.get("_props") or {}
        for f in ("Damage", "ArmorDamage", "PenetrationPower", "StimulatorBuffs", "EffectsDamage", "PainkillerDuration",
                  "MaxHpResource", "hpResourceRate", "UseTime", "Weight", "StackMaxSize", "InsuranceDisabled", "CanSellOnRagfair"):
            if f in p:
                print(f"     {f} = {json.dumps(p[f], ensure_ascii=False)[:120]}")
    print("\n== suspicious ==")
    print("  keyish but not classified:", [(items[k]['_name']) for k in keyish_but_not_key[:20]])
    print("  templates missing _props:", [(items[k]['_name']) for k in missing_props[:10]])
    print("  unknown tpls in profile:", len(unknown_profile_tpls), "total instances:", sum(unknown_profile_tpls.values()))
    print("  unknown tpls inside secure container:", len(unknown_in_sec))
    print("  keys with grids(!):", [k for k in keys if is_container(k)])
    print("  profile items in containers (instances):", len(cont_items))
    print("  output files:", targets_path, baseline_path)
    print("  sizes:", os.path.getsize(targets_path), os.path.getsize(baseline_path))


if __name__ == "__main__":
    main()
