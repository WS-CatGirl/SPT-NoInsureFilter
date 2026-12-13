# No Insure Filter (server-side mod, SPT 4.1.6)

**English** | [简体中文](README.md)

On server startup this mod rewrites the item template table's `InsuranceDisabled` flag, so that **every key**, **every container with storage grids**, and **every item in the explicit list** can no longer be insured in the client insurance UI. It also clears existing insurance policies stored in profiles.

---

## What it does

- All keys (including mod-added keys that are "clones whose `parentId` points at a key node") → not insurable
- All containers with storage grids (backpacks, rigs, secure containers, boxes, …; zero-area display-only items excluded) → not insurable
- Templates of container contents (the explicit list in `insure-targets.json`) → not insurable
- Existing insurance policies in profiles → cleared on startup (`InsuranceList` persisted empty + in-memory policy reset)
- Only `InsuranceDisabled` is touched; `items.json` is never written and no other property is modified

## Server-side only — no client install needed

This is a **pure server-side mod** with no client component:

| Evidence | Meaning |
| --- | --- |
| `TargetFramework` is `net10.0` | SPT server plugin framework (the client is Unity/IL2CPP, not .NET 10) |
| References only `SPTarkov.Server.Core` / `SPTarkov.DI` / `SPTarkov.Common` | Server-side assemblies only |
| No `BepInEx`, `Assembly-CSharp` or `Client.dll` anywhere | Zero client footprint in this repository |

**Nothing has to be installed on the client** — the stock SPT client is enough. The server patches its in-memory template table during `PostLoad`; the client fetches that same table via `/client/items` on login, and the insurance UI reads the very same field. Every player on the server benefits.

## Installation

1. Put the build output (or the built source output) into:

   ```text
   <SPT root>\SPT_Runtime\user\mods\NoInsureFilter\
   ```

   The folder needs: `NoInsureFilter.dll`, `config.json`, `insure-targets.json`. `package.json` may be included too (human-readable metadata; SPT 4.1.6 does not read it).

2. Restart the SPT server. **A server restart is required** — the mod only runs at server startup.

3. Log the client in again (to rebuild the template cache); the insurance UI then reflects the change.

> Only one dll is loaded: SPT treats every dll in a mod folder as a mod, so do not drop dependency dlls in there.

## Usage

### When does it take effect

- Server startup: one patching pass plus policy clearing (`OnLoad`)
- The first few update ticks re-check (`IOnUpdate`) in case another mod injects items after `PostLoad`
- The client must log in again to receive the new template table; restarting the server restores vanilla behaviour (all changes are in memory)

### `config.json`

| Field | Default | Purpose |
| --- | --- | --- |
| `enabled` | `true` | Master switch; `false` disables everything |
| `dryRun` | `false` | Dry run: only count matches, do not patch templates or clear policies |
| `disableKeys` | `true` | Make all keys uninsurable |
| `disableContainers` | `true` | Make all storage containers uninsurable |
| `disableExplicitTpls` | `true` | Make templates from `insure-targets.json` uninsurable |
| `clearExistingPolicies` | `true` | Clear existing insurance policies on startup |
| `writeReport` | `true` | Whether to write `report.json` |
| `reportFile` | `"report.json"` | Report file name |
| `auditTpls` | eTG-c, Propital | Audit items: their properties are snapshotted into the report for "was it changed?" checks |
| `suspectNameHints` | `key` / `钥匙` / `ключ` | Keywords for the "looks like a key but did not match a key node" suspect list |

> Keys absent from `config.json` fall back to the code defaults (for example the file ships without `dryRun`; add `"dryRun": true` yourself to try it out).

If unsure, set `dryRun` to `true` first, check the match counts in `report.json`, then turn it off.

### Reading the startup log

The server console prints a stats line such as:

```text
scanned=... keys=... containers=... explicit=... newlyPatched=... disabledTotal=...
cleared insurance ... pendingPolicies=... inRaidMarks=...
```

- `disabledTotal` — number of templates that are uninsurable after this run
- the `cleared insurance` line — how many profiles/policies were cleared

### `report.json`

Overwritten on every startup with match counts, the suspect list (`suspects`), container roots (`containerRoots`) and property snapshots of the audit items. Look here first when asking "why can this thing still be insured?".

## Disabling / uninstalling

- Temporarily disable: set `enabled` to `false` in `config.json` and restart the server
- Full uninstall: delete the whole `user\mods\NoInsureFilter\` folder and restart the server (templates revert to vanilla; already-cleared policies are not restored automatically)

## Using from source (no tags, no releases)

**This repository publishes no Git tags and no Release / binary packages.** Just take the source and build it yourself:

```bash
git clone https://github.com/WS-CatGirl/SPT-NoInsureFilter.git
cd SPT-NoInsureFilter

# Looks for SPT_Runtime next to the repo by default; or point it at yours
dotnet build -c Release -p:SptDir="D:\SPT\SPT_Runtime"
```

Output goes to `bin\Release\`: `NoInsureFilter.dll` + `config.json` + `insure-targets.json`; drop the whole folder into `SPT_Runtime\user\mods\`.

Requires the .NET 10 SDK (`TargetFramework=net10.0`).

Why no releases: everything this mod does is driven by `config.json` and `insure-targets.json`, so the source itself is the only distributable. Building locally guarantees it matches your SPT version and avoids binary/source drift.

## How it works (brief)

- Entry point: `[Injectable(InjectionType.Singleton, OnLoadOrder.PostLoad)]` + `IOnLoad.OnLoadAsync`, after every mod has injected its items
- Template table: injects `TemplateTable`; `Items` is a `Dictionary<MongoId, TemplateItem>`; `/client/items` serialises the in-memory table per request, so no cache rebuild is needed
- Key detection: walks up `TemplateItem.Parent` until it hits a key node (Key / KeyMechanical / Keycard)
- Container detection: any grid in `Properties.Grids` with `cellsH * cellsV > 0`
- Safety net: `explicitTpls` in `insure-targets.json` covers items that are not a direct child of any container
- Policy clearing: `InsuranceService.ResetInsurance(sessionId)` + `profile.InsuranceList.Clear()` + `SaveServer.SaveProfileAsync`

Details: `docs/insure-research.md` (measured notes on SPT 4.1.6 server mod contracts and insurance resolution).

## Compatibility

- SPT 4.1.x (developed and verified against 4.1.6 / game 0.16.9.5)
- If a client plugin rewrites `InsuranceDisabled` again, the UI may show it changed back; the server-side decision still wins
- Interaction with "insurance restore" / "insurance cost" mods has not been verified one by one — check their logs when in doubt

## License

MIT — see `LICENSE`.

## Open-source notes

- No keys, `.env`, logs or build artifacts are committed; `bin/`, `obj/` and `report.json` are filtered by `.gitignore`
- `insure-targets.json` is generated by `tools/make_targets.py` and can be regenerated per SPT version
- Commits are GPG-signed (`Good signature`); verify with `git log --show-signature`
