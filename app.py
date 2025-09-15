import os
import logging
from threading import Condition
from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix
from extensions import db

# Configure logging
logging.basicConfig(level=logging.DEBUG)
# Reduce noisy request logging from Werkzeug in normal operation
logging.getLogger('werkzeug').setLevel(logging.WARNING)


# Create the app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "dev-secret-key-change-in-production")
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

# Configure the database
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///social_monitoring.db")
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}

# Initialize the app with the extension
db.init_app(app)

# In-process notifier for analytics updates (used by SSE endpoint)
# Note: single-process only. For multi-process deployments, use Redis/WS or other pub/sub.
app.analytics_cond = Condition()
app.analytics_version = 0

def publish_analytics_update():
    """Notify any SSE listeners that analytics changed."""
    with app.analytics_cond:
        app.analytics_version += 1
        app.analytics_cond.notify_all()

# Attach helper to app for easy import from routes
app.publish_analytics_update = publish_analytics_update

with app.app_context():
    # Import models to ensure tables are created
    # models import is deferred to avoid circular imports
    import models  # noqa: F401
    db.create_all()
    # ----- Runtime schema fix: add `headless` column to scraping_job if missing -----
    try:
        # Use SQLite PRAGMA to inspect table columns
        conn = db.engine.connect()
        from sqlalchemy import text
        res = conn.execute(text("PRAGMA table_info(scraping_job)" )).fetchall()
        cols = [r[1] for r in res]
        if 'headless' not in cols:
            # SQLite supports ADD COLUMN for simple additions
            conn.execute(text("ALTER TABLE scraping_job ADD COLUMN headless BOOLEAN DEFAULT 1"))
            logging.info("Added missing 'headless' column to scraping_job table")
        # Add `cancel_requested` column if it's missing (added later in development)
        if 'cancel_requested' not in cols:
            conn.execute(text("ALTER TABLE scraping_job ADD COLUMN cancel_requested BOOLEAN DEFAULT 0"))
            logging.info("Added missing 'cancel_requested' column to scraping_job table")
        # Add start_date and end_date columns (date only)
        if 'start_date' not in cols:
            conn.execute(text("ALTER TABLE scraping_job ADD COLUMN start_date DATE"))
            logging.info("Added missing 'start_date' column to scraping_job table")
        if 'end_date' not in cols:
            conn.execute(text("ALTER TABLE scraping_job ADD COLUMN end_date DATE"))
            logging.info("Added missing 'end_date' column to scraping_job table")
        # Ensure Tweet table has job_id column for safe cleanup
        res_tweet = conn.execute(text("PRAGMA table_info(tweet)" )).fetchall()
        tweet_cols = [r[1] for r in res_tweet]
        if 'job_id' not in tweet_cols:
            conn.execute(text("ALTER TABLE tweet ADD COLUMN job_id INTEGER"))
            logging.info("Added missing 'job_id' column to tweet table")
        conn.close()
    except Exception as e:
        logging.exception("Could not apply runtime DB schema fix: %s", e)
    # ----- Cleanup: remove any incomplete or stuck scraping jobs left in 'running' or 'pending' state -----
    try:
        # Import models here to avoid circular import at module level
        from models import ScrapingJob, Tweet
        # Find jobs that are still marked as running or pending (likely from crashed/restarted server)
        stuck_jobs = ScrapingJob.query.filter(ScrapingJob.status.in_(['running', 'pending'])).all()
        if stuck_jobs:
            logging.info(f"Cleaning up {len(stuck_jobs)} stuck scraping job(s) on startup")
        for sj in stuck_jobs:
            try:
                # Remove tweets associated with this job by job_id if available, else fall back to search params
                if hasattr(Tweet, 'job_id'):
                    Tweet.query.filter(Tweet.job_id == sj.id).delete()
                else:
                    Tweet.query.filter(
                        Tweet.search_query == sj.search_query,
                        Tweet.search_type == sj.search_type
                    ).delete()
                db.session.delete(sj)
            except Exception as ex:
                logging.exception("Error deleting stuck job %s: %s", getattr(sj, 'id', None), ex)
        db.session.commit()
    except Exception as e:
        logging.exception("Could not cleanup stuck scraping jobs on startup: %s", e)
    
    # Import and register routes
    from routes import *
