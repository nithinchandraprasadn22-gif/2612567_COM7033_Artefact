# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Safe redirect check (prevents open redirects).

After login the app returns the user to the page they first asked for,
using the `next` query parameter. If we redirected to any value blindly,
an attacker could send a link like /auth/login?next=https://evil.example
and the real login page would forward the victim to a fake site. We only
allow local paths that start with a single "/".
"""

from urllib.parse import urlparse


def is_safe_redirect(target):
    if not target or not isinstance(target, str):
        return False
    # Backslashes are treated like slashes by some browsers ("/\evil.com").
    if "\\" in target:
        return False
    # Control characters (for example a newline) are never valid in a path.
    if any(ord(ch) < 32 for ch in target):
        return False
    parsed = urlparse(target)
    # No scheme (http:, javascript:) and no host part allowed.
    if parsed.scheme or parsed.netloc:
        return False
    # Must be an absolute local path, but not "//host" (protocol relative).
    return target.startswith("/") and not target.startswith("//")
