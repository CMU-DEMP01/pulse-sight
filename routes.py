import json
import threading
from datetime import datetime, timedelta
from time import sleep
from flask import render_template, request, jsonify, redirect, url_for, send_file
from app import app, db
from models import Tweet, ScrapingJob
from twitter_scraper import Twitter_Scraper
import pandas as pd
import io
import csv
from collections import Counter

# --------------------  DASHBOARD  --------------------
@app.route('/')
def dashboard():
    # Get page number from query params (?page=2), default to 1
    page = request.args.get('page', 1, type=int)

    # Paginate tweets (20 per page, newest first)
    tweets = Tweet.query.order_by(Tweet.scraped_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )

    # Recent jobs remain limited to 10 (no pagination)
    recent_jobs = ScrapingJob.query.order_by(ScrapingJob.created_at.desc()).limit(10).all()

    return render_template(
        "dashboard.html",
        tweets=tweets,   # Use tweets.items in template
        jobs=recent_jobs
    )

# --------------------  SCRAPING  --------------------
@app.route('/start_scraping', methods=['POST'])
def start_scraping():
    data = request.get_json() or {}
    search_query = data.get('search_query', '').strip()
    search_type = data.get('search_type', 'query')
    max_tweets = int(data.get('max_tweets', 50))
    # default to False unless explicitly requested
    headless = bool(data.get('headless', False))

    if not search_query:
        return jsonify({'error': 'Search query is required'}), 400

    try:
        job = ScrapingJob()
        job.search_query = search_query
        job.search_type = search_type
        job.max_tweets = max_tweets
        job.headless = headless
        job.status = 'pending'
        db.session.add(job)
        db.session.commit()

        # Keep only 2 newest jobs
        keep_ids = [j.id for j in ScrapingJob.query.order_by(ScrapingJob.created_at.desc()).limit(2).all()]
        for old in ScrapingJob.query.filter(~ScrapingJob.id.in_(keep_ids)).all():
            Tweet.query.filter(Tweet.job_id == old.id).delete()
            db.session.delete(old)
        db.session.commit()

        threading.Thread(target=run_scraping_job, args=(job.id,), daemon=True).start()
        return jsonify({'success': True, 'job_id': job.id})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def run_scraping_job(job_id):
    with app.app_context():
        job = ScrapingJob.query.get(job_id)
        if not job:
            return
        job.status = 'running'
        db.session.commit()

        def progress_cb(current, total):
            update_job_progress(job_id, current, total)

        kwargs = {
            'max_tweets': job.max_tweets,
            # poster details (hover cards) are expensive and often cause many pointer actions;
            # run without poster detail extraction by default for background jobs to keep progress responsive.
            'scrape_poster_details': False,
            'progress_callback': progress_cb
        }
        if job.search_type == 'username':
            kwargs['scrape_username'] = job.search_query
        elif job.search_type == 'hashtag':
            kwargs['scrape_hashtag'] = job.search_query
        else:
            kwargs['scrape_query'] = job.search_query

        scraper = Twitter_Scraper(username='', password='', **kwargs)
        scraper.headless = bool(job.headless)

        stop_evt = threading.Event()
        def monitor():
            while not stop_evt.is_set():
                with app.app_context():             # ✅  push context
                    j = ScrapingJob.query.get(job_id)
                    if j and j.cancel_requested:
                        scraper.interrupted = True
                        break
            sleep(1)
        try:
            tweets_data = scraper.run()
            saved = 0
            for t in tweets_data:
                if Tweet.query.filter_by(tweet_id=t[14]).first():
                    continue
                tw = Tweet(
                    tweet_id=t[14] or '',
                    user=t[0] or '',
                    handle=t[1] or '',
                    date_time=datetime.fromisoformat(t[2].replace('Z','+00:00')) if t[2] and t[2] != 'skip' else datetime.utcnow(),
                    verified=t[3] or False,
                    content=t[4] or '',
                    reply_cnt=t[5] or '0',
                    retweet_cnt=t[6] or '0',
                    like_cnt=t[7] or '0',
                    analytics_cnt=t[8] or '0',
                    tags=t[9] or [],
                    mentions=t[10] or [],
                    emojis=t[11] or [],
                    profile_img=t[12] or '',
                    tweet_link=t[13] or '',
                    user_id=t[15] or '',
                    following_cnt=t[16] or '0',
                    followers_cnt=t[17] or '0',
                    search_query=job.search_query,
                    search_type=job.search_type,
                    job_id=job.id
                )
                db.session.add(tw)
                saved += 1
            db.session.commit()

            job.status = 'completed'
            job.total_tweets = saved
            job.completed_at = datetime.utcnow()
            db.session.commit()
            app.publish_analytics_update()
        except Exception as e:
            job.status = 'failed'
            job.error_message = str(e)
            job.completed_at = datetime.utcnow()
            db.session.commit()
        finally:
            stop_evt.set()

def update_job_progress(job_id, current, total):
    with app.app_context():
        job = ScrapingJob.query.get(job_id)
        if job:
            job.progress = current
            db.session.commit()

# --------------------  JOB CONTROL  --------------------
@app.route('/cancel_job/<int:job_id>', methods=['POST'])
def cancel_job(job_id):
    job = ScrapingJob.query.get_or_404(job_id)
    if job.status not in ('running', 'pending'):
        return jsonify({'error': 'Can only cancel pending or running jobs'}), 400
    job.cancel_requested = True
    db.session.commit()
    return jsonify({'success': True})

@app.route('/delete_job/<int:job_id>', methods=['DELETE'])
def delete_job(job_id):
    job = ScrapingJob.query.get_or_404(job_id)
    if job.status == 'running':
        return jsonify({'error': 'Cannot delete a running job'}), 400
    Tweet.query.filter(Tweet.job_id == job.id).delete()
    db.session.delete(job)
    db.session.commit()
    return jsonify({'success': True})

@app.route('/job_status/<int:job_id>')
def job_status(job_id):
    job = ScrapingJob.query.get(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    total_tweets = Tweet.query.filter_by(job_id=job.id).count()
    return jsonify({
        "id": job.id,
        "status": job.status,
        "search_query": job.search_query,
        "search_type": job.search_type,
        "created_at": job.created_at.isoformat(),
        "error_message": job.error_message,
        "total_tweets": total_tweets,
    "progress": job.progress,
    "headless": bool(job.headless)
    })

# --------------------  ANALYTICS  --------------------
@app.route('/analytics_data')
def analytics_data():
    tweets = Tweet.query.all()
    analytics = {
        'total_tweets': len(tweets),
        'total_engagement': 0,
        'avg_likes': 0,
        'avg_retweets': 0,
        'avg_replies': 0,
        'top_hashtags': [],
        'top_mentions': [],
        'sentiment_distribution': {'positive': 0, 'neutral': 0, 'negative': 0},
        'tweets_over_time': [],
        'engagement_over_time': []
    }
    if tweets:
        def to_int(field):
            try:
                return int(field.replace(',', ''))
            except:
                return 0
        total_likes = sum(to_int(t.like_cnt) for t in tweets)
        total_rt = sum(to_int(t.retweet_cnt) for t in tweets)
        total_rep = sum(to_int(t.reply_cnt) for t in tweets)
        analytics['total_engagement'] = total_likes + total_rt + total_rep
        analytics['avg_likes'] = total_likes / len(tweets)
        analytics['avg_retweets'] = total_rt / len(tweets)
        analytics['avg_replies'] = total_rep / len(tweets)

        hashtags = [tag for t in tweets for tag in (t.tags or [])]
        mentions = [m for t in tweets for m in (t.mentions or [])]
        analytics['top_hashtags'] = [{'tag': tag, 'count': c} for tag, c in Counter(hashtags).most_common(10)]
        analytics['top_mentions'] = [{'mention': m, 'count': c} for m, c in Counter(mentions).most_common(10)]

        pos = ['good','great','awesome','excellent','amazing','love','best','fantastic','wonderful']
        neg = ['bad','terrible','awful','hate','worst','horrible','disappointing','sad','angry']
        for t in tweets:
            txt = t.content.lower()
            p = sum(txt.count(w) for w in pos)
            n = sum(txt.count(w) for w in neg)
            if p > n:
                analytics['sentiment_distribution']['positive'] += 1
            elif n > p:
                analytics['sentiment_distribution']['negative'] += 1
            else:
                analytics['sentiment_distribution']['neutral'] += 1

        by_day = {}
        eng_by_day = {}
        for t in tweets:
            day = t.date_time.strftime('%Y-%m-%d') if t.date_time else 'unknown'
            by_day[day] = by_day.get(day, 0) + 1
            eng = to_int(t.like_cnt) + to_int(t.retweet_cnt) + to_int(t.reply_cnt)
            eng_by_day[day] = eng_by_day.get(day, 0) + eng
        sorted_days = sorted(by_day.keys())
        analytics['tweets_over_time'] = [{'date': d, 'count': by_day[d]} for d in sorted_days]
        analytics['engagement_over_time'] = [{'date': d, 'engagement': eng_by_day[d]} for d in sorted_days]
    return jsonify(analytics)

@app.route('/events')
def events():
    def gen():
        yield 'event: ping\ndata: 1\n\n'
        cond = app.analytics_cond
        last = app.analytics_version
        while True:
            with cond:
                cond.wait(timeout=30)
                if app.analytics_version != last:
                    last = app.analytics_version
                    yield f'data: {{"updated":{last}}}\n\n'
                else:
                    yield ':\n\n'
    return app.response_class(gen(), mimetype='text/event-stream')

# --------------------  EXPORT  --------------------
@app.route('/export_data')
def export_data():
    tweets = Tweet.query.all()
    si = io.StringIO()
    cw = csv.writer(si)
    cw.writerow(['Tweet ID','User','Handle','Date Time','Verified','Content','Reply Count','Retweet Count','Like Count','Analytics Count','Hashtags','Mentions','Tweet Link','Search Query','Search Type'])
    for t in tweets:
        cw.writerow([t.tweet_id,t.user,t.handle,t.date_time.isoformat() if t.date_time else '',t.verified,t.content,t.reply_cnt,t.retweet_cnt,t.like_cnt,t.analytics_cnt,', '.join(t.tags or []),', '.join(t.mentions or []),t.tweet_link,t.search_query,t.search_type])
    si.seek(0)
    return send_file(io.BytesIO(si.getvalue().encode()), mimetype='text/csv', as_attachment=True, download_name=f'social_monitoring_{datetime.utcnow():%Y%m%d_%H%M%S}.csv')

# --------------------  SEARCH  --------------------
@app.route('/search_tweets')
def search_tweets():
    q = request.args.get('query', '').strip()
    stype = request.args.get('search_type', 'all')
    page = int(request.args.get('page', 1))
    per = int(request.args.get('per_page', 20))
    tq = Tweet.query
    if q:
        if stype == 'username':
            tq = tq.filter(Tweet.handle.ilike(f'%{q}%'))
        elif stype == 'hashtag':
            tq = tq.filter(Tweet.tags.contains([q]))
        else:
            tq = tq.filter(Tweet.content.ilike(f'%{q}%'))
    tq = tq.order_by(Tweet.date_time.desc())
    res = tq.paginate(page=page, per_page=per, error_out=False)
    return jsonify({
        'tweets': [t.to_dict() for t in res.items],
        'total': res.total,
        'pages': res.pages,
        'current_page': page,
        'has_next': res.has_next,
        'has_prev': res.has_prev
    })

# --------------------  DETAIL  --------------------
@app.route('/tweet/<int:tweet_id>')
def tweet_detail(tweet_id):
    tweet = Tweet.query.get_or_404(tweet_id)
    return render_template('tweet_detail.html', tweet=tweet)