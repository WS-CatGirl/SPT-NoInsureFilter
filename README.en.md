# No Insure Filter (server-side mod, SPT 4.1.6)

**English** | [简体中文](README.md)

A **server-only** SPT mod: marks **keys** and **containers** as **non-insurable**, so death actually costs you the gear.

> ⚠️ **Purpose: this is a difficulty mod, not a bug fix.**
> It *deliberately* makes keys, secure containers, doc bags, item/weapon cases, THICC cases and similar containers non-insurable — death means loss, forcing risk awareness and careful loadout planning. If you want a looser experience, turn the switches off in `config.json` instead of treating it as a malfunction.

---

## What it does

On server startup it rewrites `InsuranceDisabled` in the in-memory item template table, so the following items become **unselectable / non-insurable** in the client insurance UI:

| Category | Blocked | Notes |
| --- | --- | --- |
| All **keys** | ✅ yes | Includes mod-added keys via cloned templates whose `parentId` points at a key node; resolved by ancestor chain, never by name |
| All **containers** (have storage grids) | ✅ yes | Secure containers (SICC / Kappa / WZ), Docbag, item case, weapon case, med case, ammo case, money case, pistol case, THICC cases, … |
| Entries in `insure-targets.json` | ✅ yes | Fallback list for container contents whose templates are not direct children of any container |
| **Backpacks** | ❌ no | Difficulty without annoyance |
| **Rigs / armored rigs** | ❌ no | Both share one base class and are released together |
| **Pockets** | ❌ no | Built-in character container |
| Ordinary gear / ammo / meds / weapons | ❌ no | Untouched |

And: **existing insurance policies are cleared** (`InsuranceList` wiped on disk + in-memory policies reset) so old policies cannot linger.

Only the `InsuranceDisabled` field is touched; `items.json` is **never written**, no other property is modified, and everything happens in server memory — restart the server and it is back to vanilla.

## Server-required, optional F12 toggle plugin on the client

| Evidence | Meaning |
| --- | --- |
| `TargetFramework=net10.0` | SPT server plugin framework (the client is Unity/IL2CPP, not .NET 10) |
| References `SPTarkov.Server.Core` / `SPTarkov.DI` / `SPTarkov.Common` only | all server assemblies |

The server patches the table at `PostLoad`; the client fetches the same data via `/client/items` on login, and the insurance screen reads that very field. Applies to every player on the server.

**Nothing on the client is required** — the stock SPT client is enough. If you want an in-game F12 toggle, drop in the optional plugin from `client/` (see below); it only reads/writes the server's `enabled` field and touches no game logic.

## Installation

1. Drop the build output into:

   ```text
   <SPT root>\SPT_Runtime\user\mods\NoInsureFilter\
   ```

   At minimum: `NoInsureFilter.dll`, `config.json`, `insure-targets.json`. `package.json` may be included (human-readable metadata; SPT 4.1.6 does not read it).

2. Restart the SPT server — the mod only runs on server startup.

3. Re-login once on the client (template cache rebuild); the insurance screen then reflects it.

4. (Optional) For an in-game F12 toggle: copy the built `NoInsureFilter.Client.dll` from `client/NoInsureFilter.Client` into

   ```text
   <SPT root>\BepInEx\plugins\NoInsureFilter\
   ```

   Start the game and press F12 to find **NoInsureFilter Client** in BepInEx ConfigurationManager.
   (A change made in F12 also needs a **server restart** to take effect — see "In-game toggle".)

> Only `NoInsureFilter.dll` is loaded: SPT treats **every** dll in a mod folder as a mod, so never drop dependency dlls in there.

## Usage

### When it applies

- Once at server startup: patch + clear policies (`OnLoad`, `OnLoadOrder.PostLoad`, i.e. after all mods injected)
- Re-checked during the first few updates (`IOnUpdate`) in case another mod injects items after `PostLoad`
- The client must re-login to receive the new templates; restarting the server fully reverts everything

### `config.json`

| Key | Default | Meaning |
| --- | --- | --- |
| `enabled` | `true` | master switch; `false` disables everything (a change here, or via F12, needs a server restart) |
| `dryRun` | `false` | dry run: count only, patch nothing, clear nothing |
| `disableKeys` | `true` | keys non-insurable |
| `disableContainers` | `true` | storage containers non-insurable (excluding the gear below) |
| `disableExplicitTpls` | `true` | `insure-targets.json` list non-insurable |
| `clearExistingPolicies` | `true` | clear existing insurance policies at startup |
| `writeReport` | `true` | write `report.json` |
| `reportFile` | `"report.json"` | report file name |
| `auditTpls` | eTG-c, Propital | items whose property snapshot is written into the report for A/B comparison |
| `suspectNameHints` | `key` / `钥匙` / `ключ` | keywords for the "looks like a key but did not hit a key node" suspect list |
| `excludedContainerBases` | backpack / rig+armored rig / pockets base ids | container base classes that are **skipped** (backpack `5448e53e…`, rig `5448e528…`, pockets `557596e6…`) |

> Keys absent from `config.json` use code defaults (e.g. add `"dryRun": true` yourself if you want a dry run).
> Want backpacks and rigs blocked too? Set `excludedContainerBases` to `[]`.

### In-game toggle (F12, optional)

> ⚠️ **This toggle does not take effect immediately.** The mod reads `enabled` only once, at SPT
> server **startup**. After changing it in F12 you must **restart the SPT server and re-login the
> client**. F12 only writes the value to a file; it does **not** alter any data in the running game.

With the client plugin installed: press `F12` in game → **NoInsureFilter Client** → "常规 Setting" → "启用禁保模块（改动需重启服务端才生效）" (default: on).

- The toggle writes `enabled` into the server file `SPT_Runtime\user\mods\NoInsureFilter\config.json`;
- It applies at the **next server start**, not in the current session;
- The plugin reads the file value on startup, so the F12 state always matches the server side;
- Not installing the plugin changes nothing: editing `enabled` in `config.json` by hand does the same job.

### Reading the startup log

```text
[NoInsureFilter] pass 'OnLoad': scanned=5655 keys=279 containers=287 excludedGear=161 explicit=498 newlyPatched=498 disabledTotal=868
[NoInsureFilter] cleared insurance for profile <id>: pendingPolicies=0 inRaidMarks=N
```

| Field | Meaning |
| --- | --- |
| `scanned` | item templates scanned |
| `keys` | templates classified as keys |
| `containers` | container templates made non-insurable |
| `excludedGear` | containers skipped because they hit `excludedContainerBases` (backpacks / rigs / pockets) |
| `explicit` | explicit-list hits |
| `newlyPatched` | templates newly rewritten this pass |
| `disabledTotal` | total templates non-insurable after the pass |
| `cleared insurance` | policy-cleanup result |

### `report.json`

Overwritten at each startup: hit counts (including `excludedContainerGear`), suspect list (`suspects`), container roots (`containerRoots`), and audited item snapshots. Check it first when something is still insurable.

## Disable / uninstall

- Temporarily: set `enabled` to `false`, restart the server
- Containers only: set `disableContainers` to `false`
- Completely: delete `user\mods\NoInsureFilter\`, restart the server (templates revert; **cleared policies are not restored**)
- Toggle plugin: delete `BepInEx\plugins\NoInsureFilter\`; the mod itself is unaffected

## Build from source (no tags, no releases)

**This repository publishes no Git tags and no release binaries.** Grab the source and build it:

```bash
git clone https://github.com/WS-CatGirl/SPT-NoInsureFilter.git
cd SPT-NoInsureFilter

# looks for SPT_Runtime next to the repo by default; override with -p:SptDir
dotnet build -c Release -p:SptDir="D:\SPT\SPT_Runtime"
```

Output in `bin\Release\`: `NoInsureFilter.dll` + `config.json` + `insure-targets.json`; copy the folder into `SPT_Runtime\user\mods\`.

Requires the .NET 10 SDK (`TargetFramework=net10.0`).

The optional F12 toggle plugin builds separately:

```bash
dotnet build client/NoInsureFilter.Client/NoInsureFilter.Client.csproj -c Release -p:GameDir="D:\SPT"
```

Output `NoInsureFilter.Client.dll` goes into `BepInEx\plugins\NoInsureFilter\`. Requires .NET SDK 8+ (`netstandard2.1`, matching the Unity 2022 managed assemblies shipped with the game) and references `BepInEx\core\BepInEx.dll` plus `EscapeFromTarkov_Data\Managed\UnityEngine*.dll`; `GameDir` defaults to "repo lives inside the SPT root".

## How it works

- Entry point: `[Injectable(InjectionType.Singleton, OnLoadOrder.PostLoad)]` + `IOnLoad.OnLoadAsync`
- Template table: injects `TemplateTable`; `Items` is a `Dictionary<MongoId, TemplateItem>`; `/client/items` serializes the live table on every request, so memory edits need no cache rebuild
- Keys: walk the `TemplateItem.Parent` ancestor chain; hitting Key / KeyMechanical / Keycard counts as a key (name-independent)
- Containers: any grid with `cellsH * cellsV > 0`
- Exclusion: if the ancestor chain hits `excludedContainerBases` (backpack / rig+armored rig / pockets), the whole classification is skipped — neither `containers` nor `explicit` matches it
- Fallback: `explicitTpls` in `insure-targets.json` covers container contents that are not direct children of any container
- Policy clearing: `InsuranceService.ResetInsurance(sessionId)` + `profile.InsuranceList.Clear()` + `SaveServer.SaveProfileAsync`

See `docs/insure-research.md` for the measured SPT 4.1.6 server-mod contract and insurance mechanics.

## Compatibility

- SPT 4.1.x (developed and verified on 4.1.6, game 0.16.9.5)
- A client-side plugin that rewrites `InsuranceDisabled` again may make the UI disagree; server-side rules still win
- Not individually verified against insurance-restore / insurance-cost mods; read each mod's log when they conflict

## FAQ

**Why is my secure container non-insurable?** By design — all containers are blocked. Set `disableContainers` to `false` to release them.

**Why can backpacks and rigs still be insured?** They are excluded by default via `excludedContainerBases`. Empty the array to block them too.

**I changed the config and nothing happened.** Restart the server, and re-login on the client so it re-fetches `/client/items`.

**I turned it on in F12 and nothing changed.** F12 only writes `enabled` to `config.json`; the mod reads it at the next server start. Restart the SPT server and re-login.

**Does it modify my `items.json`?** No. Everything is in server memory; delete the mod and restart to revert.

## License

MIT, see `LICENSE`.
