#!/usr/bin/env python3
"""TEMPORARY probe (14 Dec 2026): which of the watched sites can GitHub's servers read, and how?
One request per URL and way of asking, a few sites in parallel, a short timeout. Prints a table; changes nothing."""
import concurrent.futures as cf, re, subprocess, sys, time
import requests

BROWSER = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140 Safari/537.36 GAMSA-update-watch"}
HONEST = {"User-Agent": "Mozilla/5.0 (compatible; GAMSA-update-watch; +https://gamsa.au/about)"}
PLAIN = {"User-Agent": "GAMSA-update-watch (+https://gamsa.au; weekly check of public health pages)"}

URLS = [
    # the 11 sources, as the robot has them
    "https://www.nhmrc.gov.au/health-advice/guidelines-care-trans-and-gender-diverse-people",
    "https://www.nhmrc.gov.au/health-advice/guidelines-care-trans-and-gender-diverse-people/advice-puberty-suppressants",
    "https://auspath.org.au/standards-of-care/",
    "https://www.tga.gov.au/feeds/alert/safety-alerts.xml",
    "https://www.tga.gov.au/feeds/alert/medicine-shortage-alerts.xml",
    "https://www.tga.gov.au/feeds/article/news.xml",
    "https://www.pbs.gov.au/info/news",
    "https://www.health.gov.au/news",
    "https://statements.qld.gov.au/",
    "https://www.rch.org.au/adolescent-medicine/gender-service/",
    "https://www.hra.nhs.uk/about-us/news-updates/",
    # the same without "www", and other official routes
    "https://nhmrc.gov.au/health-advice/guidelines-care-trans-and-gender-diverse-people",
    "https://nhmrc.gov.au/health-advice/guidelines-care-trans-and-gender-diverse-people/advice-puberty-suppressants",
    "https://nhmrc.gov.au/about-us/news-centre",
    "https://tga.gov.au/feeds/alert/safety-alerts.xml",
    "https://tga.gov.au/feeds/alert/medicine-shortage-alerts.xml",
    "https://tga.gov.au/feeds/article/news.xml",
    "https://tga.gov.au/feeds/article/safety-updates.xml",
    "https://tga.gov.au/feeds/publication/scheduling-decisions-final.xml",
    "https://health.gov.au/news/rss.xml",
    "https://www.health.gov.au/news/rss.xml",
    "https://health.gov.au/news",
    "https://pbs.gov.au/info/news",
    # robots.txt of each government host
    "https://www.nhmrc.gov.au/robots.txt", "https://www.tga.gov.au/robots.txt", "https://www.health.gov.au/robots.txt",
    "https://www.pbs.gov.au/robots.txt",
]
HOSTS_OF_INTEREST = ("nhmrc.gov.au", "tga.gov.au", "health.gov.au", "pbs.gov.au")


def one(url, headers, label):
    t = time.time()
    try:
        r = requests.get(url, headers=headers, timeout=(10, 20))
        body = r.text
        title = re.search(r"(?is)<title[^>]*>(.*?)</title>", body)
        return (label, r.status_code, round(time.time() - t, 1), len(body), (title.group(1).strip()[:60] if title else body[:50].replace("\n", " ")))
    except Exception as e:
        return (label, type(e).__name__, round(time.time() - t, 1), 0, str(e)[:70])


def curl(url, ua):
    t = time.time()
    try:
        p = subprocess.run(["curl", "-sS", "-m", "30", "-A", ua, "-o", "/tmp/c.out", "-w", "%{http_code} v%{http_version} %{size_download}", url],
                           capture_output=True, text=True, timeout=40)
        return ("curl-h2" , (p.stdout or p.stderr).strip()[:80], round(time.time() - t, 1))
    except Exception as e:
        return ("curl-h2", type(e).__name__, round(time.time() - t, 1))


def probe(url):
    rows = [one(url, BROWSER, "py-browserUA"), one(url, HONEST, "py-honestUA")]
    if any(h in url for h in HOSTS_OF_INTEREST) and "robots" not in url:
        rows.append(curl(url, HONEST["User-Agent"]))
    return url, rows


def main():
    print("runner:", subprocess.run(["curl", "--version"], capture_output=True, text=True).stdout.split("\n")[0])
    with cf.ThreadPoolExecutor(max_workers=5) as ex:
        results = list(ex.map(probe, URLS))
    for url, rows in results:
        print("\n" + url)
        for r in rows:
            print("   ", *r)
    # what the Internet Archive has (no "save" request): newest good copy of the blocked sites
    print("\n== Internet Archive newest copy (CDX, no save request)")
    for url in URLS[:11]:
        try:
            rows = requests.get("https://web.archive.org/cdx/search/cdx", headers=PLAIN, timeout=60, params={
                "url": url, "filter": "statuscode:200", "limit": "-1", "output": "json", "fastLatest": "true"}).json()
            print("   ", url, "->", rows[-1][1] if len(rows) > 1 else "none")
        except Exception as e:
            print("   ", url, "->", type(e).__name__, str(e)[:60])
        time.sleep(1)


if __name__ == "__main__":
    main()
