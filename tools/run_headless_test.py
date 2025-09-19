import os
import sys
# Ensure repository root is on sys.path so local packages import correctly
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# Also make sure the `scraper` package modules are importable as top-level names
SCRAPER_DIR = os.path.join(ROOT, 'scraper')
if SCRAPER_DIR not in sys.path:
    sys.path.insert(0, SCRAPER_DIR)

from scraper.twitter_scraper import Twitter_Scraper

# Credentials may be passed as command-line args or via environment
username = None
password = None
if len(sys.argv) >= 3:
    username = sys.argv[1]
    password = sys.argv[2]
else:
    username = os.environ.get('TWITTER_USERNAME')
    password = os.environ.get('TWITTER_PASSWORD')

if not username or not password:
    print('Missing TWITTER_USERNAME or TWITTER_PASSWORD (provide as args or env vars); aborting')
    raise SystemExit(1)

# Masked display for logs
masked = username if len(username) <= 2 else username[0] + '...' + username[-1]
print('Starting headless test with account:', masked)

s = Twitter_Scraper(mail='', username=username, password=password, headlessState='yes', max_tweets=5, scrape_query='test')
try:
    s.login()
    s.scrape_tweets(scrape_query='test', max_tweets=5)
    print('Collected', len(s.get_tweets()))
except Exception as e:
    print('Error during test:', e)
    raise
