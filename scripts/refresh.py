#!/usr/bin/env python3
"""Refresh store.json and obtainium.json from apps.json.

For every app in apps.json this reads the GitHub repo, finds the newest
suitable release, picks the APK asset, then reads versionCode, versionName,
minSdk and the signing certificate from the APK itself. Nothing is invented:
if a value cannot be read it stays null and the run says why.

  python3 scripts/refresh.py           full refresh (needs network)
  python3 scripts/refresh.py --seed    rewrite store.json from apps.json only,
                                       leaving every release field null
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://api.github.com"
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
CHANGELOG_LIMIT = 8000
ABI = re.compile(r"(arm64-v8a|armeabi-v7a|x86_64|x86|universal)", re.I)

TOOLS_WARNED = False


def log(msg):
    print(msg, flush=True)


def load_json(name, default):
    path = os.path.join(ROOT, name)
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def write_json(name, data):
    path = os.path.join(ROOT, name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    log("wrote " + name)


def gh_get(path):
    req = urllib.request.Request(API + path, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "samforge-refresh",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    if TOKEN:
        req.add_header("Authorization", "Bearer " + TOKEN)
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        log("  ! GitHub returned %s for %s" % (e.code, path))
        return None
    except Exception as e:  # noqa: BLE001 - a network failure must not kill the run
        log("  ! request failed for %s: %s" % (path, e))
        return None


def pick_release(releases, channel):
    for rel in releases:
        if rel.get("draft"):
            continue
        if channel != "beta" and rel.get("prerelease"):
            continue
        return rel
    return None


def pick_asset(assets, pattern):
    apks = [a for a in assets if a["name"].lower().endswith(".apk")]
    if pattern:
        rx = re.compile(pattern)
        apks = [a for a in apks if rx.search(a["name"])]
    if not apks:
        return None
    universal = [a for a in apks if "universal" in a["name"].lower()]
    if universal:
        return max(universal, key=lambda a: a["size"])
    plain = [a for a in apks if not ABI.search(a["name"])]
    if plain:
        return max(plain, key=lambda a: a["size"])
    return max(apks, key=lambda a: a["size"])


def find_tool(name):
    found = shutil.which(name)
    if found:
        return found
    roots = [
        os.environ.get("ANDROID_HOME"),
        os.environ.get("ANDROID_SDK_ROOT"),
        "/usr/local/lib/android/sdk",
        os.path.expanduser("~/Android/Sdk"),
    ]
    for base in [r for r in roots if r]:
        build_tools = os.path.join(base, "build-tools")
        if not os.path.isdir(build_tools):
            continue
        for version in sorted(os.listdir(build_tools), reverse=True):
            candidate = os.path.join(build_tools, version, name)
            if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                return candidate
    return None


def apk_facts(path):
    global TOOLS_WARNED
    facts = {"versionName": None, "versionCode": None, "minSdk": None, "certSha256": None}
    aapt = find_tool("aapt") or find_tool("aapt2")
    apksigner = find_tool("apksigner")
    if not aapt and not apksigner:
        if not TOOLS_WARNED:
            log("  ! no aapt/apksigner found, versionCode and cert stay null "
                "(install Android build-tools, or let the runner provide them)")
            TOOLS_WARNED = True
        return facts
    if aapt:
        try:
            out = subprocess.run([aapt, "dump", "badging", path],
                                 capture_output=True, text=True, timeout=180).stdout
            m = re.search(r"versionCode='([^']+)'", out)
            if m:
                facts["versionCode"] = int(m.group(1))
            m = re.search(r"versionName='([^']*)'", out)
            if m:
                facts["versionName"] = m.group(1) or None
            m = re.search(r"sdkVersion:'(\d+)'", out)
            if m:
                facts["minSdk"] = int(m.group(1))
        except Exception as e:  # noqa: BLE001
            log("  ! aapt failed: %s" % e)
    if apksigner:
        try:
            out = subprocess.run([apksigner, "verify", "--print-certs", path],
                                 capture_output=True, text=True, timeout=180).stdout
            m = re.search(r"SHA-256 digest:\s*([0-9a-fA-F]+)", out)
            if m:
                raw = m.group(1).upper()
                facts["certSha256"] = ":".join(raw[i:i + 2] for i in range(0, len(raw), 2))
        except Exception as e:  # noqa: BLE001
            log("  ! apksigner failed: %s" % e)
    return facts


def download(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "samforge-refresh"})
    if TOKEN:
        req.add_header("Authorization", "Bearer " + TOKEN)
    digest = hashlib.sha256()
    with urllib.request.urlopen(req, timeout=180) as r, open(dest, "wb") as f:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            digest.update(chunk)
            f.write(chunk)
    return digest.hexdigest()


def base_entry(app):
    package = app["id"]
    icon_rel = app.get("icon") or ("apps/%s/icon.png" % package)
    icon = icon_rel if os.path.isfile(os.path.join(ROOT, icon_rel)) else None
    return {
        "id": package,
        "name": app["name"],
        "repo": "https://github.com/" + app["repo"],
        "category": app.get("category"),
        "summary": app.get("summary"),
        "icon": icon,
        "channel": app.get("channel", "stable"),
        "minSdk": None,
        "certSha256": None,
        "versionName": None,
        "manifestVersionName": None,
        "versionCode": None,
        "prerelease": None,
        "publishedAt": None,
        "releaseId": None,
        "apkUrl": None,
        "apkSize": None,
        "apkSha256": None,
        "releaseUrl": None,
        "changelog": None,
    }


def merge_previous(entry, previous):
    """Keep the last known release fields, but only for the same repo."""
    if not previous or previous.get("repo") != entry["repo"]:
        return entry
    for key in ("minSdk", "certSha256", "versionName", "manifestVersionName", "versionCode", "prerelease",
                "publishedAt", "releaseId", "apkUrl", "apkSize", "apkSha256",
                "releaseUrl", "changelog"):
        entry[key] = previous.get(key)
    return entry


def resolve(app, previous):
    entry = base_entry(app)
    repo = app["repo"]
    channel = app.get("channel", "stable")
    log("- %s (%s)" % (app["name"], repo))

    releases = gh_get("/repos/%s/releases?per_page=30" % repo)
    if releases is None:
        log("  ! repo or releases not reachable, keeping the previous entry")
        return merge_previous(entry, previous)
    release = pick_release(releases, channel)
    if release is None:
        log("  ! no release matches channel '%s'" % channel)
        return merge_previous(entry, previous)
    asset = pick_asset(release.get("assets") or [], app.get("asset"))
    if asset is None:
        log("  ! release %s has no APK asset" % release.get("tag_name"))
        return merge_previous(entry, previous)

    entry.update({
        "versionName": (release.get("tag_name") or "").lstrip("v") or None,
        "prerelease": bool(release.get("prerelease")),
        "publishedAt": release.get("published_at"),
        "releaseId": release.get("id"),
        "apkUrl": asset["browser_download_url"],
        "apkSize": asset.get("size"),
        "releaseUrl": release.get("html_url"),
        "changelog": (release.get("body") or "").strip()[:CHANGELOG_LIMIT] or None,
    })
    digest = asset.get("digest") or ""
    entry["apkSha256"] = digest[7:] if digest.startswith("sha256:") else None

    reuse = (previous
             and previous.get("releaseId") == entry["releaseId"]
             and previous.get("apkSha256") == entry["apkSha256"]
             and previous.get("versionCode") is not None
             and previous.get("manifestVersionName") is not None)
    if reuse:
        for key in ("versionCode", "manifestVersionName", "minSdk", "certSha256"):
            entry[key] = previous.get(key)
        log("  %s (unchanged, kept cached APK facts)" % entry["versionName"])
        return entry

    if not (find_tool("aapt") or find_tool("aapt2") or find_tool("apksigner")):
        log("  %s (no Android build-tools here, kept the release digest)" % entry["versionName"])
        return entry

    tmp = tempfile.mkdtemp(prefix="samforge-")
    apk_path = os.path.join(tmp, "app.apk")
    try:
        local_digest = download(asset["browser_download_url"], apk_path)
        if not entry["apkSha256"]:
            entry["apkSha256"] = local_digest
        facts = apk_facts(apk_path)
        entry.update({k: facts[k] for k in ("versionCode", "minSdk", "certSha256")})
        entry["manifestVersionName"] = facts["versionName"]
        tag = (release.get("tag_name") or "").lstrip("vV")
        if not re.match(r"^\d", tag):
            entry["versionName"] = facts["versionName"] or entry["versionName"]
        log("  %s (versionCode %s)" % (entry["versionName"], entry["versionCode"]))
    except Exception as e:  # noqa: BLE001
        log("  ! could not read the APK: %s" % e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return entry


def write_obtainium(entries):
    apps = []
    for entry in entries:
        if not entry.get("repo"):
            continue
        author = entry["repo"].rstrip("/").split("/")[-2]
        settings = {"includePrereleases": entry.get("channel") == "beta"}
        apps.append({
            "id": entry["id"],
            "url": entry["repo"],
            "author": author,
            "name": entry["name"],
            "additionalSettings": json.dumps(settings),
        })
    write_json("obtainium.json", {"apps": apps, "settings": None})


def main():
    seed = "--seed" in sys.argv
    config = load_json("apps.json", None)
    if not config or not config.get("apps"):
        log("apps.json is missing or empty")
        return 1
    previous = {e["id"]: e for e in (load_json("store.json", {}) or {}).get("apps", [])}

    entries = []
    for app in config["apps"]:
        if seed:
            entries.append(previous.get(app["id"]) or base_entry(app))
        else:
            entries.append(resolve(app, previous.get(app["id"])))

    store = {
        "schema": 1,
        "name": config.get("name", "SamForge"),
        "generatedAt": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "apps": entries,
    }
    write_json("store.json", store)
    write_obtainium(entries)
    unresolved = [e["id"] for e in entries if e.get("apkUrl") is None]
    if unresolved:
        log("still unresolved: " + ", ".join(unresolved))
    return 0


if __name__ == "__main__":
    sys.exit(main())
