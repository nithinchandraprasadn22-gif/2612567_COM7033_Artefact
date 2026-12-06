# NENAVATH NITHIN CHANDRA PRASAD
# STUDENT ID-2612567
"""Role-based access control (RBAC) decorator.

Every protected route declares which roles may use it, for example
@role_required("admin"). The check runs on every request (complete
mediation), not only at login. Anything not listed is denied by default.
A denied attempt is written to the audit log so administrators can spot
someone probing admin URLs.
"""

from functools import wraps

from flask import abort, request
from flask_login import current_user

from ..audit import record_event
from ..constants import AUDIT_ACCESS_DENIED, OUTCOME_DENIED, ROLES
from ..extensions import login_manager


def role_required(*allowed_roles):
    unknown = set(allowed_roles) - set(ROLES)
    if unknown:
        # Catch spelling mistakes in route definitions at start-up.
        raise ValueError(f"Unknown role(s) in role_required: {unknown}")

    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not current_user.is_authenticated:
                # Not logged in: send to the login page (HTTP 302).
                return login_manager.unauthorized()
            if current_user.role not in allowed_roles:
                record_event(
                    AUDIT_ACCESS_DENIED,
                    outcome=OUTCOME_DENIED,
                    target_type="route",
                    target_id=request.path,
                    details={"required_roles": ",".join(allowed_roles)},
                )
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator
