# SamForge

The store index for a small set of Android apps. It does not host APKs and it
does not keep its own copy of any app's details. It holds one thing: which apps
exist, where each one lives on GitHub, and the names of the files inside that
repo that describe its release.

Every app stays the owner of its own data. Update a release in the app's repo
and the store shows it, because the store was never holding a copy.

## store.json

```json
{
  "schema": 2,
  "generatedAt": "2026-12-28T02:11:00Z",
  "apps": [
    {
      "id": "com.sammonitor.app",
      "name": "Sam Monitor",
      "repo": "https://github.com/modiqev/SamMonitor",
      "branch": "main",
      "betaPath": "beta.json",
      "stablePath": "stable.json",
      "readmePath": "README.md"
    }
  ]
}
```

| field | meaning |
| --- | --- |
| `id` | the Android package name |
| `name` | the name shown in the store |
| `repo` | the app's own GitHub repository |
| `branch` | the branch the files are read from |
| `betaPath` | release file for the beta channel |
| `stablePath` | release file for the stable channel |
| `readmePath` | the app's description |

Nothing else goes in this file. No version, no size, no changelog, no date.

## What a client does with it

1. Read `store.json`.
2. For each app, build the file URL from `repo`, `branch` and the path, for
   example `https://raw.githubusercontent.com/modiqev/SamMonitor/main/beta.json`.
3. Read the release file for the channel in use. It carries `versionName`,
   `versionCode`, `apkSize`, `publishedAt`, `apkUrl`, `releaseUrl`, `minSdk`,
   `prerelease`, `channel` and `changelog`.
4. Compare `versionCode` with what is installed, and install `apkUrl` when it is
   higher.

An empty `version`, or a repo that does not exist yet, means that app has no
build on that channel. It is a normal state, not an error.

## Adding an app

Add one object to `apps` in `store.json`, in the order it should appear, and
make sure that repo has the three files it names: `beta.json`, `stable.json`
and `README.md`.
