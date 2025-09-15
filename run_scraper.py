"""
A tiny runner to start the Twitter_Scraper using env vars.

Usage: set TWITTER_USERNAME and TWITTER_PASSWORD then run with the project venv active.
This intentionally imports lazily to avoid importing Selenium when not needed.
"""
import os
import sys

TW_USER = os.environ.get("TWITTER_USERNAME")
TW_PASS = os.environ.get("TWITTER_PASSWORD")
TW_HEADLESS = os.environ.get("TW_HEADLESS", "1")

try:
    headless_flag = bool(int(TW_HEADLESS))
except Exception:
    headless_flag = True

if not TW_USER or not TW_PASS:
    print("Please set TWITTER_USERNAME and TWITTER_PASSWORD environment variables.")
    sys.exit(1)

from scraper.twitter_scraper import Twitter_Scraper

scraper = Twitter_Scraper(
    username=TW_USER,
    password=TW_PASS,
    max_tweets=100,
    scrape_latest=False,
    scrape_poster_details=False,
    headless=headless_flag,
)

try:
    scraper.run()
except Exception as e:
    print("Scraper failed:", e)
    raise