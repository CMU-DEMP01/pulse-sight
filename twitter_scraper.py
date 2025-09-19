import os
import sys
import pandas as pd

from datetime import datetime
from fake_headers import Headers
from time import sleep
import time
import logging
from selenium import webdriver
from selenium.webdriver import Chrome
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import (
    NoSuchElementException,
    StaleElementReferenceException,
    WebDriverException,
    ElementNotInteractableException,
    TimeoutException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import StaleElementReferenceException

from selenium.webdriver.chrome.webdriver import WebDriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.chrome.service import Service as ChromeService

from webdriver_manager.chrome import ChromeDriverManager
import urllib.parse
import json
import requests



# ----------------------------------------------------------------------
# Progress helper (unchanged)
# ----------------------------------------------------------------------
class Progress():
    def __init__(self, current, total) -> None:
        self.current = current
        self.total = total
        pass

    def print_progress(self, current) -> None:
        self.current = current
        # guard against division by zero
        progress = current / self.total if self.total and self.total > 0 else 0
        bar_length = 40

        progress_bar = (
            "["
            + "=" * int(bar_length * progress)
            + "-" * (bar_length - int(bar_length * progress))
            + "]"
        )
        sys.stdout.write(
            "\rProgress: [{:<40}] {:.2%} {} of {}".format(
                progress_bar, progress, current, self.total
            )
        )
        sys.stdout.flush()


# ----------------------------------------------------------------------
# Scroller helper (unchanged)
# ----------------------------------------------------------------------
class Scroller:
    def __init__(self, driver) -> None:
        self.driver = driver
        self.current_position = 0
        self.last_position = driver.execute_script("return window.pageYOffset;")
        self.scrolling = True
        self.scroll_count = 0
        pass

    def reset(self) -> None:
        self.current_position = 0
        self.last_position = self.driver.execute_script("return window.pageYOffset;")
        self.scroll_count = 0
        pass

    def scroll_to_top(self) -> None:
        self.driver.execute_script("window.scrollTo(0, 0);")
        pass

    def scroll_to_bottom(self) -> None:
        self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        pass

    def update_scroll_position(self) -> None:
        self.current_position = self.driver.execute_script("return window.pageYOffset;")
        pass


# ----------------------------------------------------------------------
# Tweet data extractor (unchanged)
# ----------------------------------------------------------------------
class Tweet:
    def __init__(
        self,
        card,
        driver: WebDriver,
        actions: ActionChains,
        scrape_poster_details=False
    ) -> None:
        self.card = card
        self.error = False
        self.tweet = None

        try:
            self.user = card.find_element(
                "xpath", './/div[@data-testid="User-Name"]//span'
            ).text
        except NoSuchElementException:
            self.error = True
            self.user = "skip"

        try:
            self.handle = card.find_element(
                "xpath", './/span[contains(text(), "@")]'
            ).text
        except NoSuchElementException:
            self.error = True
            self.handle = "skip"

        try:
            self.date_time = card.find_element("xpath", ".//time").get_attribute(
                "datetime"
            )

            if self.date_time is not None:
                self.is_ad = False
        except NoSuchElementException:
            self.is_ad = True
            self.error = True
            self.date_time = "skip"

        if self.error:
            return

        try:
            card.find_element(
                "xpath", './/*[local-name()="svg" and @data-testid="icon-verified"]'
            )
            self.verified = True
        except NoSuchElementException:
            self.verified = False

        self.content = ""
        contents = card.find_elements(
            "xpath",
            '(.//div[@data-testid="tweetText"])[1]/span | (.//div[@data-testid="tweetText"])[1]/a',
        )

        for index, content in enumerate(contents):
            self.content += content.text

        try:
            self.reply_cnt = card.find_element(
                "xpath", './/div[@data-testid="reply"]//span'
            ).text

            if self.reply_cnt == "":
                self.reply_cnt = "0"
        except NoSuchElementException:
            self.reply_cnt = "0"

        try:
            self.retweet_cnt = card.find_element(
                "xpath", './/div[@data-testid="retweet"]//span'
            ).text

            if self.retweet_cnt == "":
                self.retweet_cnt = "0"
        except NoSuchElementException:
            self.retweet_cnt = "0"

        try:
            self.like_cnt = card.find_element(
                "xpath", './/div[@data-testid="like"]//span'
            ).text

            if self.like_cnt == "":
                self.like_cnt = "0"
        except NoSuchElementException:
            self.like_cnt = "0"

        try:
            self.analytics_cnt = card.find_element(
                "xpath", './/a[contains(@href, "/analytics")]//span'
            ).text

            if self.analytics_cnt == "":
                self.analytics_cnt = "0"
        except NoSuchElementException:
            self.analytics_cnt = "0"

        try:
            self.tags = card.find_elements(
                "xpath",
                './/a[contains(@href, "src=hashtag_click")]',
            )
            self.tags = [tag.text for tag in self.tags]
        except NoSuchElementException:
            self.tags = []

        try:
            self.mentions = card.find_elements(
                "xpath",
                '(.//div[@data-testid="tweetText"])[1]//a[contains(text(), "@")]',
            )
            self.mentions = [mention.text for mention in self.mentions]
        except NoSuchElementException:
            self.mentions = []

        try:
            raw_emojis = card.find_elements(
                "xpath",
                '(.//div[@data-testid="tweetText"])[1]/img[contains(@src, "emoji")]',
            )
            self.emojis = [emoji.get_attribute("alt").encode("unicode-escape").decode("ASCII") for emoji in raw_emojis if emoji.get_attribute("alt")]
        except NoSuchElementException:
            self.emojis = []

        try:
            self.profile_img = card.find_element(
                "xpath", './/div[@data-testid="Tweet-User-Avatar"]//img'
            ).get_attribute("src")
        except NoSuchElementException:
            self.profile_img = ""

        try:
            self.tweet_link = self.card.find_element(
                "xpath",
                ".//a[contains(@href, '/status/')]",
            ).get_attribute("href")
            self.tweet_id = str(self.tweet_link.split("/")[-1]) if self.tweet_link else ""
        except NoSuchElementException:
            self.tweet_link = ""
            self.tweet_id = ""

        self.following_cnt = "0"
        self.followers_cnt = "0"
        self.user_id = None

        if scrape_poster_details:
            el_name = card.find_element(
                "xpath", './/div[@data-testid="User-Name"]//span'
            )

            # Use bounded attempts and explicit waits to avoid infinite loops
            ext_hover_card = False
            ext_user_id = False
            ext_following = False
            ext_followers = False

            hover_attempt = 0
            max_hover_attempts = 5
            hover_start = time.time()
            max_hover_time = 10  # seconds

            while not (ext_hover_card and ext_user_id and ext_following and ext_followers):
                # break if we've tried too long
                if hover_attempt >= max_hover_attempts or (time.time() - hover_start) > max_hover_time:
                    # give up gracefully
                    break

                try:
                    actions.move_to_element(el_name).perform()

                    # Wait briefly for the hover card to appear
                    try:
                        hover_card_el = WebDriverWait(self.driver, 2).until(
                            EC.presence_of_element_located((By.XPATH, '//div[@data-testid="hoverCardParent"]'))
                        )
                        ext_hover_card = True
                    except TimeoutException:
                        hover_attempt += 1
                        sleep(0.5)
                        continue

                    # Try to get user id from the follow button (best-effort)
                    try:
                        follow_btn = WebDriverWait(self.driver, 2).until(
                            EC.presence_of_element_located((By.XPATH, '//div[@data-testid="hoverCardParent"]//span[normalize-space()="Follow" or normalize-space()="Following"]'))
                        )
                        raw_user_id = follow_btn.get_attribute("data-testid")
                        self.user_id = str(raw_user_id.split("-")[0]) if raw_user_id else None
                        ext_user_id = True
                    except TimeoutException:
                        # leave ext_user_id as False and continue; avoid infinite loop
                        pass

                    # following count
                    try:
                        following_el = WebDriverWait(self.driver, 2).until(
                            EC.presence_of_element_located((By.XPATH, '//div[@data-testid="hoverCardParent"]//a[contains(@href, "/following")]//span'))
                        )
                        self.following_cnt = following_el.text or "0"
                        ext_following = True
                    except TimeoutException:
                        pass

                    # followers count
                    try:
                        followers_el = WebDriverWait(self.driver, 2).until(
                            EC.presence_of_element_located((By.XPATH, '//div[@data-testid="hoverCardParent"]//a[contains(@href, "/followers")]//span'))
                        )
                        self.followers_cnt = followers_el.text or "0"
                        ext_followers = True
                    except TimeoutException:
                        pass

                    # If we have some results, break early; otherwise increment attempt and retry
                    if ext_hover_card and (ext_user_id or ext_following or ext_followers):
                        break

                    hover_attempt += 1
                    sleep(0.5)

                except StaleElementReferenceException:
                    self.error = True
                    return
                except Exception:
                    hover_attempt += 1
                    sleep(0.5)
                    continue

            # If we failed to get any hover info, mark as error to skip heavy processing
            if not (ext_hover_card and (ext_user_id or ext_following or ext_followers)):
                self.error = True
                return

            # Reset action state if hover succeeded
            try:
                actions.reset_actions()
            except Exception:
                pass

        self.tweet = (
            self.user,
            self.handle,
            self.date_time,
            self.verified,
            self.content,
            self.reply_cnt,
            self.retweet_cnt,
            self.like_cnt,
            self.analytics_cnt,
            self.tags,
            self.mentions,
            self.emojis,
            self.profile_img,
            self.tweet_link,
            self.tweet_id,
            self.user_id,
            self.following_cnt,
            self.followers_cnt,
        )


# ----------------------------------------------------------------------
# Main scraper class (adapted for Flask integration)
# ----------------------------------------------------------------------
TWITTER_LOGIN_URL = "https://twitter.com/i/flow/login"


class Twitter_Scraper:
    def __init__(
        self,
        username,
        password,
        max_tweets=50,
        scrape_username=None,
        scrape_hashtag=None,
        scrape_query=None,
        scrape_poster_details=False,
        scrape_latest=True,
        scrape_top=False,
        progress_callback=None
    ):
        print("Initializing Twitter Scraper...")
        self.username = username
        self.password = password
        self.interrupted = False
        self.tweet_ids = set()
        self.data = []
        self.tweet_cards = []
        self.progress_callback = progress_callback
        self.scraper_details = {
            "type": None,
            "username": None,
            "hashtag": None,
            "query": None,
            "tab": None,
            "poster_details": False,
        }
        self.max_tweets = max_tweets
        self.scrape_username = scrape_username
        self.scrape_hashtag = scrape_hashtag
        self.scrape_query = scrape_query
        self.scrape_poster_details = scrape_poster_details
        self.scrape_latest = scrape_latest
        self.scrape_top = scrape_top
        # headless mode flag (can be overridden by caller)
        self.headless = False

        if scrape_username:
            self.scraper_details["type"] = "username"
            self.scraper_details["username"] = scrape_username
        elif scrape_hashtag:
            self.scraper_details["type"] = "hashtag"
            self.scraper_details["hashtag"] = scrape_hashtag
        elif scrape_query:
            self.scraper_details["type"] = "query"
            self.scraper_details["query"] = scrape_query

        self.scraper_details["poster_details"] = scrape_poster_details

        if scrape_latest:
            self.scraper_details["tab"] = "Latest"
        elif scrape_top:
            self.scraper_details["tab"] = "Top"

    def set_driver(self, driver):
        self.driver = driver
        self.actions = ActionChains(self.driver)
        self.scroller = Scroller(self.driver)

    def get_driver(self):
        print("Setup WebDriver...")
        header = Headers().generate()["User-Agent"]
        browser_option = ChromeOptions()
        browser_option.add_argument("--no-sandbox")
        browser_option.add_argument("--disable-dev-shm-usage")
        browser_option.add_argument("--ignore-certificate-errors")
        browser_option.add_argument("--disable-gpu")
        browser_option.add_argument("--disable-software-rasterizer")
        browser_option.add_argument("--disable-webgl")
        browser_option.add_argument("--log-level=3")
        browser_option.add_argument("--disable-notifications")
        browser_option.add_argument("--disable-popup-blocking")
        browser_option.add_argument("--user-agent={}".format(header))

        # Headless only if explicitly requested
        if getattr(self, 'headless', False):
            # When running headless, use a mobile user-agent and smaller viewport
            mobile_ua = (
                "Mozilla/5.0 (Linux; Android 11; SM-G998B) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/109.0.5414.87 Mobile Safari/537.36"
            )
            # override the random header with a mobile UA to match the notebook scraper
            browser_option.add_argument(f"--user-agent={mobile_ua}")
            try:
                browser_option.add_argument("--headless=new")
            except Exception:
                browser_option.add_argument("--headless")
            # Use a mobile-like window size to influence responsive content
            browser_option.add_argument('--window-size=412,915')
            print("Headless mode: using mobile user-agent and mobile viewport")
        else:
            # Ensure a reasonable window size for visible browser
            browser_option.add_argument('--start-maximized')
            browser_option.add_argument('--window-size=1920,1080')

        try:
            print("Initializing ChromeDriver...")
            driver = webdriver.Chrome(
                options=browser_option,
            )

            print("WebDriver Setup Complete")
            return driver
        except WebDriverException:
            try:
                print("Downloading ChromeDriver...")
                chromedriver_path = ChromeDriverManager().install()
                chrome_service = ChromeService(executable_path=chromedriver_path)

                print("Initializing ChromeDriver...")
                driver = webdriver.Chrome(
                    service=chrome_service,
                    options=browser_option,
                )

                print("WebDriver Setup Complete")
                return driver
            except Exception as e:
                print(f"Error setting up WebDriver: {e}")
                sys.exit(1)
        pass


    # ---------------------------
    # Login helper routines
    # ---------------------------
    def _input_username(self, username, timeout=10):
        """Locate the username input reliably and submit the username.

        Returns True on success, False otherwise.
        """
        locators = [
            (By.XPATH, "//input[@autocomplete='username']"),
            (By.XPATH, "//input[@name='text']"),
            (By.CSS_SELECTOR, "input[autocomplete='username']"),
        ]

        for loc in locators:
            try:
                el = WebDriverWait(self.driver, timeout).until(
                    EC.visibility_of_element_located(loc)
                )
                try:
                    el.clear()
                except Exception:
                    pass
                el.send_keys(username)
                el.send_keys(Keys.RETURN)
                return True
            except TimeoutException:
                continue
            except Exception:
                continue

        return False

    def _input_password(self, password, timeout=10):
        """Locate the password input reliably and submit the password.

        Returns True on success, False otherwise.
        """
        locators = [
            (By.XPATH, "//input[@autocomplete='current-password']"),
            (By.CSS_SELECTOR, "input[autocomplete='current-password']"),
            (By.CSS_SELECTOR, "input[type='password']"),
            (By.XPATH, "//input[@name='password']"),
        ]

        for loc in locators:
            try:
                el = WebDriverWait(self.driver, timeout).until(
                    EC.visibility_of_element_located(loc)
                )
                try:
                    el.clear()
                except Exception:
                    pass
                el.send_keys(password)
                el.send_keys(Keys.RETURN)
                return True
            except TimeoutException:
                continue
            except Exception:
                continue

        return False

    def login(self):
        """Login to Twitter"""
        # Try session-cookie reuse first if provided
        session_cookie_json = os.getenv('TWITTER_SESSION_COOKIE')
        if session_cookie_json:
            try:
                cookies = json.loads(session_cookie_json)
                self.driver.get(TWITTER_LOGIN_URL)
                for c in cookies:
                    # Selenium expects cookie dict with at least name and value
                    try:
                        self.driver.add_cookie(c)
                    except Exception:
                        # Some cookie fields (like sameSite) may cause issues
                        cookie = {k: v for k, v in c.items() if k in ('name', 'value', 'domain', 'path', 'expiry', 'httpOnly', 'secure')}
                        try:
                            self.driver.add_cookie(cookie)
                        except Exception:
                            continue
                self.driver.refresh()
                # If cookie restored session, we should be logged in
                try:
                    WebDriverWait(self.driver, 5).until_not(EC.url_contains('login'))
                    return True
                except TimeoutException:
                    # not logged in via cookies; continue to interactive login
                    pass
            except Exception:
                # If session cookie is malformed, ignore and continue
                pass

        print('Logging in to Twitter via interactive flow...')
        try:
            self.driver.get(TWITTER_LOGIN_URL)

            # Step 1: input username using robust explicit wait
            ok = self._input_username(self.username, timeout=10)
            if not ok:
                self.last_error = 'Username input not found on login page'
                return False

            # Step 2: wait for either password field or an "unusual activity" field
            pwd_locator = (By.XPATH, "//input[@autocomplete='current-password']")
            ocf_locator = (By.XPATH, "//input[@data-testid='ocfEnterTextTextInput']")

            try:
                # Wait up to 8s for password to appear
                WebDriverWait(self.driver, 8).until(EC.visibility_of_element_located(pwd_locator))
            except TimeoutException:
                # If password didn't show, check for ocf unusual-activity field
                try:
                    ocf_el = WebDriverWait(self.driver, 4).until(EC.visibility_of_element_located(ocf_locator))
                    # Try to satisfy the flow by entering the username/email (best-effort)
                    try:
                        ocf_el.clear()
                    except Exception:
                        pass
                    try:
                        ocf_el.send_keys(self.username)
                        ocf_el.send_keys(Keys.RETURN)
                    except Exception:
                        # If we can't type, proceed and let next waits determine outcome
                        pass

                    # After submitting ocf, wait a bit for password to appear
                    try:
                        WebDriverWait(self.driver, 8).until(EC.visibility_of_element_located(pwd_locator))
                    except TimeoutException:
                        self.last_error = 'Password input did not appear after unusual-activity step'
                        return False
                except TimeoutException:
                    self.last_error = 'Password input not found after submitting username'
                    return False

            # Step 3: input password using the helper (uses explicit waits)
            ok_pw = self._input_password(self.password, timeout=10)
            if not ok_pw:
                self.last_error = 'Failed to enter password (element not interactable or not found)'
                return False

            # Step 4: wait for navigation away from login flow or presence of a Home element
            try:
                WebDriverWait(self.driver, 12).until_not(EC.url_contains('/i/flow/login'))
            except TimeoutException:
                try:
                    WebDriverWait(self.driver, 6).until(EC.visibility_of_element_located((By.XPATH, "//a[contains(@href, '/home') or @aria-label='Home']")))
                except TimeoutException:
                    self.last_error = 'Login did not complete (timeout or blocked)'
                    return False

            return True
        except Exception as e:
            self.last_error = f'Login failed: {str(e)}'
            return False

    def navigate_to_search(self):
        """Navigate to the appropriate search page based on scraper type"""
        try:
            if self.scraper_details["type"] == "username":
                url = f"https://twitter.com/{self.scraper_details['username']}"
            elif self.scraper_details["type"] == "hashtag":
                hashtag = self.scraper_details['hashtag'].replace('#', '')
                # mirror notebook: include src param for hashtag clicks
                url = f"https://twitter.com/hashtag/{hashtag}?src=hashtag_click"
                if self.scraper_details.get("tab") == "Latest":
                    url += "&f=live"
            elif self.scraper_details["type"] == "query":
                query = self.scraper_details['query']
                # Use raw query string like the notebook version (preserve advanced operators)
                url = f"https://twitter.com/search?q={query}&src=typed_query"
                if self.scraper_details.get("tab") == "Latest":
                    url += "&f=live"
            else:
                url = "https://twitter.com/home"

            # Directly navigate to the constructed URL (avoids missing/clickable tab issues)
            print(f"Navigating to URL: {url}")
            self.driver.get(url)
            # small wait for page to load; notebook used sleep(3) so keep same
            sleep(3)

            # Try to dismiss cookie banner if present (notebook clicks 'Refuse non-essential cookies')
            try:
                accept_cookies_btn = self.driver.find_element("xpath", "//span[text()='Refuse non-essential cookies']/../../..")
                accept_cookies_btn.click()
                sleep(1)
            except Exception:
                pass

            return True
        except Exception as e:
            print(f"Navigation failed: {str(e)}")
            return False

    def get_tweets(self):
        self.data = []
        self.tweet_ids = set()

        progress = Progress(0, self.max_tweets)
        ARTICLE_XPATH = '//article[@data-testid="tweet" and not(@disabled)]'

        last_height = 0
        stale_cnt = 0

        while len(self.data) < self.max_tweets and not self.interrupted:
            cards = self.driver.find_elements(By.XPATH, ARTICLE_XPATH)
            print(f"Found {len(cards)} article elements on page (collected {len(self.data)} so far)")

            for card in cards:
                if len(self.data) >= self.max_tweets or self.interrupted:
                    break
                try:
                    tweet = Tweet(card, self.driver, self.actions, self.scrape_poster_details)
                    if not tweet.error and tweet.tweet_id and tweet.tweet_id not in self.tweet_ids:
                        self.tweet_ids.add(tweet.tweet_id)
                        self.data.append(tweet.tweet)
                        progress.print_progress(len(self.data))
                        if self.progress_callback:
                            self.progress_callback(len(self.data), self.max_tweets)
                except StaleElementReferenceException:
                    stale_cnt += 1
                    continue
                except Exception as e:
                    # any other error → log once and continue
                    if "Error extracting tweet" not in str(e):  # avoid double-log
                        print(f"Error extracting tweet: {e}")
                    continue

            # ------ scroll & break if page stops growing ------
            if len(self.data) < self.max_tweets and not self.interrupted:
                self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                sleep(2)
                new_height = self.driver.execute_script("return document.body.scrollHeight")
                if new_height == last_height:
                    # page didn't grow; stop trying
                    break
                last_height = new_height

        print(f"\nScraping finished.  {len(self.data)} tweets collected.  (Ignored {stale_cnt} stale elements)")
        return self.data

    def run(self):
        """Main scraping method"""
        # Get Twitter credentials from environment (recommended secure storage)
        twitter_username = os.getenv("TWITTER_USERNAME", "")
        twitter_password = os.getenv("TWITTER_PASSWORD", "")

        # If constructor provided credentials, prefer those (but env is safer)
        if getattr(self, 'username', None):
            twitter_username = self.username
        if getattr(self, 'password', None):
            twitter_password = self.password

        if not twitter_username or not twitter_password:
            # If token-based auth present, prefer that
            bearer_token = os.getenv('TWITTER_BEARER_TOKEN')
            if bearer_token:
                # Token-only mode: caller must provide search via API (not implemented here)
                print('Bearer token provided; token-based scraping is not implemented in this scraper.')
                return []
            else:
                print('Twitter credentials not provided; aborting run()')
                return []

        self.username = twitter_username
        self.password = twitter_password

        # Initialize driver
        try:
            self.driver = self.get_driver()
            self.set_driver(self.driver)
        except Exception as e:
            print(f'Failed to initialize webdriver: {e}')
            return []

        # Attempt login; if it fails, try once more then gracefully abort
        logged_in = False
        try:
            logged_in = self.login()
        except Exception:
            logged_in = False

        if not logged_in:
            # Try a single retry after a short backoff
            sleep(1)
            try:
                logged_in = self.login()
            except Exception:
                logged_in = False

        if not logged_in:
            # If interactive login failed and a bearer token exists, we could switch to token flow
            print(f'Login failed: {getattr(self, "last_error", "unknown")}. Aborting scraping run.')
            # Ensure driver is closed
            try:
                if hasattr(self, 'driver'):
                    self.driver.quit()
            except Exception:
                pass
            return []

        # Optionally save session cookies for reuse (caller can store in TWITTER_SESSION_COOKIE)
        try:
            cookies = self.driver.get_cookies()
            # Note: storing raw cookies in an env var is convenient for development; for production use secure secret stores
            os.environ['TWITTER_SESSION_COOKIE'] = json.dumps(cookies)
        except Exception:
            pass

        # Navigate and scrape
        if not self.navigate_to_search():
            print('Failed to navigate to search page')
            try:
                self.driver.quit()
            except Exception:
                pass
            return []

        tweets = self.get_tweets()

        try:
            if hasattr(self, 'driver'):
                self.driver.quit()
        except Exception:
            pass

        return tweets