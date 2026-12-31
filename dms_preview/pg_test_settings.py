from .settings import *
import os
from urllib.parse import urlparse, unquote

uri=urlparse(os.environ["DMS_TEST_DATABASE_URL"])
DATABASES={"default":{"ENGINE":"django.db.backends.postgresql","NAME":unquote(uri.path.lstrip("/")),
    "HOST":uri.hostname,"PORT":uri.port,"USER":unquote(uri.username or ""),
    "PASSWORD":unquote(uri.password or ""),"CONN_MAX_AGE":0}}
