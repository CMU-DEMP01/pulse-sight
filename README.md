# PulseSight — Run instructions

Prerequisites
- Python 3.11+ installed and on PATH
- Google Chrome installed (for Selenium)

Steps (PowerShell)

1. Open PowerShell and change to project folder:

    cd /d e:\2025\september\DEMP\PulseSight

2. Create and activate virtual environment:

    python -m venv venv
    .\venv\Scripts\Activate.ps1

3. Install dependencies:

    pip install -r requirements.txt

4. (Optional) Allow running the activation script for this session if blocked:

    Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

5. Run the web app:

    python main.py

6. Run the scraper (in a separate terminal with the venv activated):

    $env:TWITTER_USERNAME = "your_username"
    $env:TWITTER_PASSWORD = "your_password"
    python run_scraper.py

Notes
- The app uses SQLite by default and will create `social_monitoring.db` in the project root.
- `webdriver-manager` will download the appropriate ChromeDriver automatically.
- If you need to run Selenium headless, edit `twitter_scraper.py` to ensure headless options are set.
