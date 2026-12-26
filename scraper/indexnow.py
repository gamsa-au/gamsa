#!/usr/bin/env python3
"""Tell Bing (and the other IndexNow search engines) which gamsa.au pages changed. live.yml runs it once a release or data
update is live and has passed the live check. It sends the pages the live sitemap dates today or yesterday (Adelaide time),
and the pages that show the refreshed supply and PBS data. The key file static/4a74589828bfffd5ccd804e43f732ee8.txt proves
the site owns the key. Always exits 0: a search engine that is down is not a problem with the site."""
import datetime, json, re, sys, urllib.request, zoneinfo
KEY, SITE = "4a74589828bfffd5ccd804e43f732ee8", "https://gamsa.au"


def changed(sitemap, today):
    """The addresses to send, in sitemap order."""
    recent = {str(today), str(today - datetime.timedelta(days=1))}
    data = re.compile(re.escape(SITE) + r"/(supply|alerts|costs(/.*)?|medicines(/.*)?)?$")
    return [u for u, day in re.findall(r"<loc>([^<]+)</loc><lastmod>([^<]+)</lastmod>", sitemap) if day in recent or data.match(u)]


def main():
    try:
        # Cloudflare turns away Python's own name, so it says who it is
        req = urllib.request.Request(SITE + "/sitemap.xml", headers={"User-Agent": "GAMSA IndexNow (+https://gamsa.au)"})
        with urllib.request.urlopen(req, timeout=30) as r: sitemap = r.read().decode()
        urls = changed(sitemap, datetime.datetime.now(zoneinfo.ZoneInfo("Australia/Adelaide")).date())
        body = json.dumps({"host": "gamsa.au", "key": KEY, "keyLocation": f"{SITE}/{KEY}.txt", "urlList": urls}).encode()
        req = urllib.request.Request("https://api.indexnow.org/indexnow", body, {"Content-Type": "application/json; charset=utf-8"})
        with urllib.request.urlopen(req, timeout=30) as r: print(f"IndexNow: {len(urls)} pages sent, HTTP {r.status}")
    except Exception as e:
        print(f"IndexNow: not sent ({e})")
    return 0


if __name__ == "__main__": sys.exit(main())
