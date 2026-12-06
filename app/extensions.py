# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Third-party security extensions, created once and attached in create_app().

Each one was chosen for a specific threat (see docs/03_Design_Document.md):
- Flask-Login   -> spoofing: session based authentication
- CSRFProtect   -> spoofing/tampering: CSRF tokens on every POST form
- Flask-Limiter -> denial of service and password guessing: rate limits
- Talisman      -> information disclosure/elevation: security headers and CSP
  (Talisman keeps its settings on the object itself, so create_app() makes
  one Talisman per app instead of sharing a module-level instance.)
"""

from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect

login_manager = LoginManager()
csrf = CSRFProtect()
# Limits are counted per client IP address. Behind a reverse proxy the real
# address is restored by ProxyFix (see create_app), so all users do not
# share one counter.
limiter = Limiter(key_func=get_remote_address)

# Content Security Policy: the browser may only load scripts, styles, fonts
# and images from our own origin. There is no inline JavaScript in any
# template, so even if an attacker manages to store <script> text, the
# browser refuses to run it. frame-ancestors 'none' blocks clickjacking.
CONTENT_SECURITY_POLICY = {
    "default-src": "'self'",
    "script-src": "'self'",
    "style-src": "'self'",
    "img-src": "'self' data:",
    "font-src": "'self'",
    "object-src": "'none'",
    "base-uri": "'self'",
    "form-action": "'self'",
    "frame-ancestors": "'none'",
}

PERMISSIONS_POLICY = {
    "geolocation": "()",
    "camera": "()",
    "microphone": "()",
    "payment": "()",
}
