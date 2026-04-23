"""Admin blueprint for SAGE-3 configuration."""

from flask import Blueprint, render_template, request, redirect, url_for, flash

from CTFd.models import db
from CTFd.utils import get_config, set_config
from CTFd.utils.decorators import admins_only

sage_admin = Blueprint(
    "sage_admin",
    __name__,
    template_folder="templates",
)

CONFIG_KEYS = [
    "sage_server_url",
    "sage_service_token",
    "sage_api_key",
    "sage_global_board_id",
    "sage_global_room_id",
]


@sage_admin.route("/admin/sage")
@admins_only
def config_redirect():
    """Redirect /admin/sage to /admin/sage/config."""
    return redirect(url_for("sage_admin.config_view"))


@sage_admin.route("/admin/sage/config", methods=["GET"])
@admins_only
def config_view():
    """Render SAGE configuration form."""
    values = {key: get_config(key, "") for key in CONFIG_KEYS}
    return render_template("admin/sage/config.html", config=values)


@sage_admin.route("/admin/sage/config", methods=["POST"])
@admins_only
def config_save():
    """Save SAGE configuration values."""
    for key in CONFIG_KEYS:
        value = request.form.get(key, "").strip()
        set_config(key, value)

    flash("SAGE configuration saved.", "success")
    return redirect(url_for("sage_admin.config_view"))


@sage_admin.route("/admin/sage/retry", methods=["POST"])
@admins_only
def trigger_retry():
    """Manually trigger a retry for all failed board creations."""
    from flask import current_app
    from .retry import RetryDaemon

    worker = RetryDaemon(current_app._get_current_object())
    worker._retry_failed()
    flash("Retry triggered for failed board creations.", "success")
    return redirect(url_for("sage_admin.config_view"))
