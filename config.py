class Production:
    DEBUG = False


class Development(Production):
    TEMPLATES_AUTO_RELOAD = True
    SEND_FILE_MAX_AGE_DEFAULT = 0
