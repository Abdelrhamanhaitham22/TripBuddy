from database import DATABASE as GUIDE_DATABASE


class Production:
    DEBUG = False
    PLAN_REQUEST_BYTES = 8192
    DATABASE = GUIDE_DATABASE


class Development(Production):
    TEMPLATES_AUTO_RELOAD = True
    SEND_FILE_MAX_AGE_DEFAULT = 0
