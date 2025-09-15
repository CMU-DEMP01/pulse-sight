from extensions import db
from datetime import datetime
from sqlalchemy import Text, JSON

class Tweet(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tweet_id = db.Column(db.String(100), unique=True, nullable=False)
    user = db.Column(db.String(255), nullable=False)
    handle = db.Column(db.String(255), nullable=False)
    date_time = db.Column(db.DateTime, nullable=False)
    verified = db.Column(db.Boolean, default=False)
    content = db.Column(Text, nullable=False)
    reply_cnt = db.Column(db.String(50), default="0")
    retweet_cnt = db.Column(db.String(50), default="0")
    like_cnt = db.Column(db.String(50), default="0")
    analytics_cnt = db.Column(db.String(50), default="0")
    tags = db.Column(JSON)  # Store hashtags as JSON array
    mentions = db.Column(JSON)  # Store mentions as JSON array
    emojis = db.Column(JSON)  # Store emojis as JSON array
    profile_img = db.Column(db.String(500))
    tweet_link = db.Column(db.String(500))
    user_id = db.Column(db.String(100))
    # Link back to the scraping job that produced this tweet (optional)
    job_id = db.Column(db.Integer, db.ForeignKey('scraping_job.id'))
    following_cnt = db.Column(db.String(50), default="0")
    followers_cnt = db.Column(db.String(50), default="0")
    scraped_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Search parameters used to find this tweet
    search_query = db.Column(db.String(500))
    search_type = db.Column(db.String(50))  # 'username', 'hashtag', 'query'
    
    def to_dict(self):
        return {
            'id': self.id,
            'tweet_id': self.tweet_id,
            'user': self.user,
            'handle': self.handle,
            'date_time': self.date_time.isoformat() if self.date_time else None,
            'verified': self.verified,
            'content': self.content,
            'reply_cnt': self.reply_cnt,
            'retweet_cnt': self.retweet_cnt,
            'like_cnt': self.like_cnt,
            'analytics_cnt': self.analytics_cnt,
            'tags': self.tags or [],
            'mentions': self.mentions or [],
            'emojis': self.emojis or [],
            'profile_img': self.profile_img,
            'tweet_link': self.tweet_link,
            'user_id': self.user_id,
            'following_cnt': self.following_cnt,
            'followers_cnt': self.followers_cnt,
            'scraped_at': self.scraped_at.isoformat() if self.scraped_at else None,
            'search_query': self.search_query,
            'search_type': self.search_type
            ,
            'job_id': self.job_id
        }

class ScrapingJob(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    search_query = db.Column(db.String(500), nullable=False)
    search_type = db.Column(db.String(50), nullable=False)
    max_tweets = db.Column(db.Integer, default=50)
    status = db.Column(db.String(50), default='pending')  # pending, running, completed, failed
    progress = db.Column(db.Integer, default=0)
    total_tweets = db.Column(db.Integer, default=0)
    headless = db.Column(db.Boolean, default=True)
    # When true, background job should stop as soon as possible
    cancel_requested = db.Column(db.Boolean, default=False)
    # Optional date range for the scraping job (inclusive)
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    error_message = db.Column(Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    
    def to_dict(self):
        return {
            'id': self.id,
            'search_query': self.search_query,
            'search_type': self.search_type,
            'max_tweets': self.max_tweets,
            'status': self.status,
            'progress': self.progress,
            'total_tweets': self.total_tweets,
            'headless': self.headless,
            'start_date': self.start_date.isoformat() if self.start_date else None,
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'error_message': self.error_message,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None
        }
