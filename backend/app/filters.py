"""Jinja helpers for consistent number formatting and shared page values."""


def gpa(value):
    return "—" if value is None else f"{value:.2f}"


def pct(value, digits=0):
    return "—" if value is None else f"{value:.{digits}f}%"


def register(app):
    from .services import alert_count

    app.jinja_env.filters["gpa"] = gpa
    app.jinja_env.filters["pct"] = pct
    # Globals (not a context processor) so imported macros can use them too.
    app.jinja_env.globals.update(
        term_name=app.config["TERM_NAME"],
        threshold=app.config["ATTENDANCE_THRESHOLD"],
        alert_count=alert_count,
    )
