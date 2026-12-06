# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Production server using Waitress (works on Windows and Linux).

Run behind an HTTPS reverse proxy (nginx, Caddy or IIS). The app itself
listens only on 127.0.0.1 by default, so it cannot be reached directly
from the network without TLS. See docs/06_Deployment_Guide.md.

    FLASK_CONFIG=production BEHIND_PROXY=1 python serve.py
"""

import os

from waitress import serve

from app import create_app

app = create_app(os.environ.get("FLASK_CONFIG", "production"))

if __name__ == "__main__":
    options = {
        "host": os.environ.get("HOST", "127.0.0.1"),
        "port": int(os.environ.get("PORT", "8000")),
        "threads": int(os.environ.get("THREADS", "8")),
        # Waitress refuses bodies larger than this before Flask sees them.
        "max_request_body_size": 1024 * 1024,
        "ident": "",  # do not advertise the server name and version
    }
    if app.config.get("BEHIND_PROXY"):
        # Waitress removes X-Forwarded-* headers unless they come from a
        # proxy it trusts. Trust only the reverse proxy's own address, so
        # the app sees the real client IP (rate limits, audit) and knows
        # the original request was HTTPS (secure cookies, no redirect loop).
        options.update(
            trusted_proxy=os.environ.get("TRUSTED_PROXY", "127.0.0.1"),
            trusted_proxy_count=1,
            trusted_proxy_headers="x-forwarded-for x-forwarded-proto x-forwarded-host",
            clear_untrusted_proxy_headers=True,
        )
    serve(app, **options)
