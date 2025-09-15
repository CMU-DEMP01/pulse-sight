from app import app, db
from models import ScrapingJob, Tweet
import routes
import datetime

class FakeScraper:
    def __init__(self, username, password, max_tweets=50, scrape_poster_details=False, progress_callback=None, **kwargs):
        self.progress_callback = progress_callback
        self.max_tweets = max_tweets

    def run(self):
        data = []
        now = datetime.datetime.utcnow().isoformat() + 'Z'
        for i in range(3):
            if self.progress_callback:
                # report progress
                self.progress_callback(i + 1, self.max_tweets)
            data.append((
                f'User{i}',
                f'@handle{i}',
                now,
                False,
                f'Content {i}',
                '0','0','0','0', [], [], [], '', f'https://twitter.com/status/{i}', f'{i}', f'user{i}', '0','0'
            ))
        return data


if __name__ == '__main__':
    with app.app_context():
        job = ScrapingJob(search_query='smoke test', search_type='query', max_tweets=3, headless=True, status='pending')
        db.session.add(job)
        db.session.commit()

        # Monkeypatch the scraper used in routes
        routes.Twitter_Scraper = FakeScraper

        # Run the job synchronously
        routes.run_scraping_job(job.id)

        j = ScrapingJob.query.get(job.id)
        tweets = Tweet.query.filter_by(search_query='smoke test').all()
        print('job', j.status, j.total_tweets, 'error:', j.error_message)
        print('tweets saved', len(tweets))
        if tweets:
            print('first tweet:', tweets[0].to_dict())
