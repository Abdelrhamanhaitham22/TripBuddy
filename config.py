from datetime import timedelta
from secrets import token_bytes

from database import DATABASE as GUIDE_DATABASE


def signing_key():
    path = GUIDE_DATABASE.with_name("session.key")
    if not path.exists():
        return token_bytes(32)
    key = path.read_bytes()
    if len(key) < 32:
        raise ValueError("Session key is too short")
    return key


class Production:
    SECRET_KEY = signing_key()
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_DURATION = timedelta(days=14)
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)
    DEBUG = False
    PLAN_REQUEST_BYTES = 8192
    DATABASE = GUIDE_DATABASE


class Development(Production):
    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_SECURE = False
    TEMPLATES_AUTO_RELOAD = True
    SEND_FILE_MAX_AGE_DEFAULT = 0
