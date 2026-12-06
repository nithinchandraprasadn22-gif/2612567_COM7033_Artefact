# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Entry point used by the Flask CLI (flask --app wsgi ...) and by WSGI servers.

The configuration is chosen by the FLASK_CONFIG environment variable.
If it is not set, the production settings are used (secure default).
"""

from app import create_app

app = create_app()
