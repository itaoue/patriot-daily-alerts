import os


def _database_url() -> str:
    url = os.environ.get("DATABASE_URL", "")
    if url.startswith("postgres://"):
        # Railway / Heroku style URL; SQLAlchemy 2 requires the postgresql:// scheme
        url = url.replace("postgres://", "postgresql://", 1)
    if not url:
        os.makedirs(os.path.join(os.path.dirname(__file__), "..", "instance"), exist_ok=True)
        url = "sqlite:///" + os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "instance", "pda.sqlite")
        )
    return url


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    SQLALCHEMY_DATABASE_URI = _database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    SITE_NAME = os.environ.get("SITE_NAME", "Patriot Daily Alerts")
    SITE_URL = os.environ.get("SITE_URL", "https://patriotdailyalerts.com").rstrip("/")
    SITE_TAGLINE = os.environ.get("SITE_TAGLINE", "Real American news, delivered daily.")
    CONTACT_EMAIL = os.environ.get("CONTACT_EMAIL", "news@patriotdailyalerts.com")

    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
    PUBLISH_TOKEN = os.environ.get("PUBLISH_TOKEN", "")  # bearer token for the content pipeline
    AUTO_SEED = os.environ.get("AUTO_SEED", "1") == "1"

    # Optional: push new subscribers to BigMailer (same integration as RetireBrief)
    BIGMAILER_API_KEY = os.environ.get("BIGMAILER_API_KEY", "")
    BIGMAILER_BRAND_ID = os.environ.get("BIGMAILER_BRAND_ID", "")
    BIGMAILER_LIST_ID = os.environ.get("BIGMAILER_LIST_ID", "")
    # list that collects every subscriber who clicked a poll answer in the email ("PDA Poll Clickers"); "" turns it off
    BIGMAILER_POLL_LIST_ID = os.environ.get("BIGMAILER_POLL_LIST_ID", "8df66911-f03a-471d-8e7c-1629ffb2174d")
    # text field on BigMailer contacts that receives the post-vote savings answer (lt20k / 20k / 50k / 250k / na)
    BIGMAILER_SAVINGS_FIELD = os.environ.get("BIGMAILER_SAVINGS_FIELD", "PDA_SAVINGS")

    GA_MEASUREMENT_ID = os.environ.get("GA_MEASUREMENT_ID", "G-7J6WNSF6DJ")  # GA4 property 371513253

    # Everflow publisher API: conversions come in by postback and are reconciled from the reporting API once a day.
    EVERFLOW_API_KEY = os.environ.get("EVERFLOW_API_KEY", "")
    EVERFLOW_API_URL = os.environ.get("EVERFLOW_API_URL", "https://api.eflow.team").rstrip("/")
    EVERFLOW_TIMEZONE_ID = int(os.environ.get("EVERFLOW_TIMEZONE_ID", "80"))  # Everflow's id for America/Los_Angeles
    EVERFLOW_POSTBACK_KEY = os.environ.get("EVERFLOW_POSTBACK_KEY", "")  # optional; derived from SECRET_KEY when empty
    SCHEDULE_EVERFLOW = os.environ.get("SCHEDULE_EVERFLOW", "05:00")  # daily reconcile, HH:MM in SCHEDULE_TZ

    # In-app scheduler: the site triggers the GitHub workflows itself (GitHub's cron kept dropping runs).
    # Needs a fine-grained token with Actions: read and write on the repo; times are HH:MM in SCHEDULE_TZ.
    GITHUB_DISPATCH_TOKEN = os.environ.get("GITHUB_DISPATCH_TOKEN", "")
    GITHUB_REPO = os.environ.get("GITHUB_REPO", "itaoue/patriot-daily-alerts")
    GITHUB_REF = os.environ.get("GITHUB_REF", "main")
    SCHEDULE_TZ = os.environ.get("SCHEDULE_TZ", "America/Los_Angeles")
    SCHEDULE_STORIES = os.environ.get("SCHEDULE_STORIES", "19:00")      # 5 stories, published
    SCHEDULE_NEWSLETTER = os.environ.get("SCHEDULE_NEWSLETTER", "20:00")  # daily issue -> BigMailer draft
    # Senior Save Wave's daily workflow (repo itaoue/senior_benefits_signup) is dispatched from here too. The
    # token needs Actions: read and write on THAT repo; by default the main token is tried.
    SSW_DISPATCH_TOKEN = os.environ.get("SSW_DISPATCH_TOKEN", "") or GITHUB_DISPATCH_TOKEN
    SCHEDULE_SSW = os.environ.get("SCHEDULE_SSW", "13:00")  # writes tomorrow's articles + email draft

    POSTS_PER_PAGE = 12
    # editor notifications (new comments, contact messages): set NOTIFY_EMAIL plus RESEND_API_KEY or SMTP_*
    NOTIFY_EMAIL = os.environ.get("NOTIFY_EMAIL", "")
    MAIL_FROM = os.environ.get("MAIL_FROM", "")
    RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")
    SMTP_HOST = os.environ.get("SMTP_HOST", "")
    SMTP_PORT = os.environ.get("SMTP_PORT", "587")
    SMTP_USER = os.environ.get("SMTP_USER", "")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
    COMMENTS_ENABLED = os.environ.get("COMMENTS_ENABLED", "1") == "1"
    COMMENTS_AUTO_APPROVE = os.environ.get("COMMENTS_AUTO_APPROVE", "0") == "1"  # default: hold for review in the newsroom
    COMMENTS_PER_HOUR = int(os.environ.get("COMMENTS_PER_HOUR", "5"))  # per visitor
    # optional offer shown under poll results (same shape as content/newsletter/config.json "sponsor")
    POLL_SPONSOR = None
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("FLASK_ENV", "production") == "production"
