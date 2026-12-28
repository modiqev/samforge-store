<div align="center">

# SamForge

**A private app store for the apps I build.**

One registry. Every app. Straight from the repository that made it.

![Platform](https://img.shields.io/badge/platform-Android-3DDC84?style=flat-square&logo=android&logoColor=white)
![Schema](https://img.shields.io/badge/registry-schema%202-8A7BFF?style=flat-square)
![Licence](https://img.shields.io/badge/licence-MIT-8A7BFF?style=flat-square)

</div>

---

## Why

An app store for a handful of apps, on a handful of devices, does not need a company in the middle. SamForge replaces the middle: a repository I control holds the catalogue, each app's own repository holds its releases, and the client does the rest.

## What it does

- **Library** — every app in the registry, with its current release, size and install state.
- **Updates** — one check across every app, and an install when something new is there.
- **Install from source** — the APK comes directly from the app's own GitHub release, with its size and SHA-256 published beside it.
- **No account, no sign-in, no console to visit.**

## How it works

Two layers, and nothing running in between.

```
store.json                    ← the registry: which apps exist, and where their files live
   │
   └── modiqev/SamMonitor     ← beta.json · stable.json · README.md
```

The registry never stores version numbers. It points at each app's repository, and the client reads the release files there. Publishing an update touches one repository — the app's own — and nothing else.

Add an app and the diagram grows by one line. The client reads whatever the registry lists.

## The registry

`store.json`, at the root of this repository.

| Field | Type | Meaning |
| --- | --- | --- |
| `schema` | number | Registry format version. Currently `2`. |
| `generatedAt` | string | ISO-8601 timestamp of the last edit. Informational. |
| `apps` | array | One object per app, in display order. |

Each entry in `apps`:

| Field | Example | Meaning |
| --- | --- | --- |
| `id` | `com.sammonitor.app` | The app's application ID. Unique, and how the client recognises an installed app. |
| `name` | `Sam Monitor` | Display name. |
| `repo` | `https://github.com/modiqev/SamMonitor` | The repository holding this app's release files. |
| `branch` | `main` | The branch those files are read from. |
| `betaPath` | `beta.json` | Release file for the beta channel. |
| `stablePath` | `stable.json` | Release file for the stable channel. |
| `readmePath` | `README.md` | The app's own README, shown inside the client. |

## Release files

Each app repository carries `beta.json` and `stable.json`. The client reads one of them, depending on the channel it is tracking.

```json
{
  "channel": "beta",
  "version": "0.5.0-beta.12",
  "versionCode": 10012,
  "publishedAt": "2026-12-25",
  "notes": "…",
  "apkUrl": "https://github.com/…/app.apk",
  "releaseUrl": "https://github.com/…/releases/tag/v0.5.0-beta.12",
  "sha256": "…",
  "sizeBytes": 16204800,
  "minSdk": 24,
  "prerelease": true
}
```

| Field | Type | Meaning |
| --- | --- | --- |
| `channel` | string | `beta` or `stable`. |
| `version` | string | The version as displayed. |
| `versionCode` | number | The integer the client compares against the installed build. It must increase with every release. |
| `publishedAt` | string | Release date, `YYYY-MM-DD`. |
| `notes` | string | Changelog text. |
| `apkUrl` | string | Direct download URL of the APK asset. |
| `releaseUrl` | string | The GitHub release page for that build. |
| `sha256` | string | Lowercase hex SHA-256 of the APK. |
| `sizeBytes` | number | APK size in bytes. |
| `minSdk` | number | Minimum Android API level the APK runs on. |
| `prerelease` | boolean | Whether GitHub marks the release as a prerelease. |

`versionName`, `apkSize` and `changelog` are accepted as aliases for `version`, `sizeBytes` and `notes`.

## Publishing an update

1. Build the APK.
2. Create a GitHub release in the app's repository and attach the APK to it.
3. Update that repository's `beta.json`: `version`, `versionCode`, `publishedAt`, `notes`, `apkUrl`, `releaseUrl`, `sha256`, `sizeBytes`.
4. Commit.

The client sees it on its next check. No registry edit, no release process, nothing to publish anywhere else.

## Adding an app

1. Copy an entry in `store.json`.
2. Change `id`, `name` and `repo`.
3. Make sure that repository has `beta.json`, `stable.json` and `README.md` at the paths named.
4. Commit.

## Design

Dark only. Three accent schemes — Iris, Cobalt and Chartreuse — over one card token shared by every surface: 24dp radius, 16dp padding, 24dp between cards, 40dp between sections. Everything animates except the system status and gesture bars.

## Building

Android Studio with JDK 17. Open the project and run the `app` configuration, or build from the command line:

```bash
./gradlew assembleDebug
```

## Licence

MIT.
