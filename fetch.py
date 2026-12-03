"""Fetch (and cache) the raw data scan.py needs. Read-only GET calls only.

Sources
- https://docs.composio.dev/data/toolkits.json -> raw/toolkits_docs.json
  (public catalog; field composioManagedAuthSchemes picks the toolkits)
- GET /api/v3/toolkits/{slug} -> raw/toolkits/{slug}.json
  (composio_managed_auth[].scopes.available = scopes the managed app can request;
   auth_config_details[].fields...scopes default = scopes requested by default)
- GET /api/v3/tools?toolkit_slug={slug}&toolkit_versions=latest -> raw/tools/{slug}_p{n}.json
  (each tool's `scopes` and `scope_requirements` {all_of:[{any_of:[...]}]})

The API key is read from the COMPOSIO_API_KEY environment variable (or a composio.env file) and never printed.
Calls are spaced 0.6 s apart; cached files are reused, so a re-run makes no calls.
"""
import json, os, sys, time, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(ROOT, "raw")
BASE = "https://backend.composio.dev/api/v3"


def key():
    if os.environ.get("COMPOSIO_API_KEY"):
        return os.environ["COMPOSIO_API_KEY"]
    for line in open(os.environ.get("COMPOSIO_ENV_FILE", "composio.env"), encoding="utf-8"):
        if line.startswith("COMPOSIO_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"')
    sys.exit("no key")


KEY = key()
_last = [0.0]


def get(url, tries=4):
    for i in range(tries):
        wait = 0.6 - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        req = urllib.request.Request(url, headers={"x-api-key": KEY, "User-Agent": "scope-health-scan/1"})
        try:
            return json.load(urllib.request.urlopen(req, timeout=90))
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and i < tries - 1:
                time.sleep(5 * (i + 1)); continue
            return {"_error": e.code, "_url": url.replace(KEY, "")}
        except Exception as e:  # network hiccup
            if i < tries - 1:
                time.sleep(5 * (i + 1)); continue
            return {"_error": str(e)}


def cached(path, url):
    if os.path.exists(path):
        return json.load(open(path, encoding="utf-8"))
    data = get(url)
    json.dump(data, open(path, "w", encoding="utf-8"), indent=1)
    return data


def managed_slugs():
    cat = json.load(open(os.path.join(RAW, "toolkits_docs.json"), encoding="utf-8"))
    return sorted(t["slug"] for t in cat if t.get("composioManagedAuthSchemes"))


def main():
    os.makedirs(os.path.join(RAW, "toolkits"), exist_ok=True)
    os.makedirs(os.path.join(RAW, "tools"), exist_ok=True)
    slugs = managed_slugs()
    print(len(slugs), "managed toolkits")
    for n, s in enumerate(slugs, 1):
        cached(os.path.join(RAW, "toolkits", f"{s}.json"), f"{BASE}/toolkits/{s}")
        cursor, page = None, 1
        while True:
            url = f"{BASE}/tools?toolkit_slug={s}&toolkit_versions=latest&limit=200&include_deprecated=false"
            if cursor:
                url += f"&cursor={cursor}"
            d = cached(os.path.join(RAW, "tools", f"{s}_p{page}.json"), url)
            cursor = d.get("next_cursor")
            if not cursor or not d.get("items"):
                break
            page += 1
        print(f"{n}/{len(slugs)} {s} pages={page}", flush=True)


if __name__ == "__main__":
    main()
