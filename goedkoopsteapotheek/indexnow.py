"""Tells Bing and other IndexNow engines which pages changed since the last run (Google ignores IndexNow; it reads
the sitemap). Uses INDEXNOW_KEY, or indexnow_key in config/site.json (any 32+ character hex string); build.py publishes the key file.

python -m goedkoopsteapotheek.indexnow --dist dist    (every country site under dist/ with a sitemap.xml)
"""
import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlparse

from .util import CACHE, env, load_json, log, save_json, setup_logging, site_config

ENDPOINTS = ("https://api.indexnow.org/indexnow", "https://www.bing.com/indexnow")  # the shared address, then Bing's own
ENDPOINT = ENDPOINTS[0]
STATE = CACHE / "indexnow.json"


def changed_urls(sitemap_xml, state):
    pairs = re.findall(r"<loc>(.*?)</loc><lastmod>(.*?)</lastmod>", sitemap_xml)
    return [u for u, lm in pairs if state.get(u) != lm], dict(pairs)


def submit(xml, key, state):
    """Sends the changed URLs of one site (one host). Returns how many were accepted."""
    urls, current = changed_urls(xml, state)
    if not urls:
        log.info("indexnow: nothing changed")
        return 0
    import requests
    host = urlparse(urls[0]).netloc
    if host.endswith(".pages.dev"):  # the temporary address: search engines should learn the own domain, not this one
        log.info("indexnow: %s is the temporary pages.dev address: skipped until the own domain is live", host)
        return 0
    sent = 0
    for i in range(0, len(urls), 10000):
        batch = urls[i:i + 10000]
        body = {"host": host, "key": key, "keyLocation": f"https://{host}/{key}.txt", "urlList": batch}
        for endpoint in ENDPOINTS:  # the shared address can refuse us (403) while the key file is readable: then ask Bing itself
            r = requests.post(endpoint, json=body, timeout=60)
            log.info("indexnow: %d urls of %s -> HTTP %s at %s%s", len(batch), host, r.status_code, urlparse(endpoint).netloc,
                     "" if r.status_code in (200, 202) else ": " + (r.text or "")[:200].replace("\n", " "))
            if r.status_code in (200, 202):
                break
        if r.status_code not in (200, 202):
            break
        sent += len(batch)
    state.update({u: current[u] for u in urls[:sent]})
    return sent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default="dist")
    a = ap.parse_args()
    setup_logging()
    key = env("INDEXNOW_KEY") or site_config().get("indexnow_key")
    if not key:
        log.info("INDEXNOW_KEY not set: skipped")
        return
    state = load_json(STATE, {})
    sent = 0
    for sitemap in sorted(Path(a.dist).glob("*/sitemap.xml")):
        sent += submit(sitemap.read_text(encoding="utf-8"), key, state)
    if sent:
        save_json(STATE, state)


if __name__ == "__main__":
    main()
