import io
import os
from datetime import datetime

import qrcode
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    send_file,
    abort,
)
from flask_login import (
    LoginManager,
    login_user,
    logout_user,
    login_required,
    current_user,
)

from config import Config
from models import db, Officer, Violation

VIOLATION_TYPES = [
    "No Helmet",
    "No Seatbelt",
    "Overspeeding",
    "Signal Jump",
    "Wrong Side Driving",
    "Illegal Parking",
    "Driving Without License",
    "Using Phone While Driving",
    "Drunk Driving",
    "Expired Registration / Insurance",
    "Other",
]


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    os.makedirs(os.path.join(app.instance_path), exist_ok=True)
    os.makedirs(app.config["QR_FOLDER"], exist_ok=True)

    db.init_app(app)

    login_manager = LoginManager()
    login_manager.login_view = "login"
    login_manager.login_message = "Please log in to access the officer panel."
    login_manager.login_message_category = "warning"
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return Officer.query.get(int(user_id))

    # ------------------------------------------------------------------
    # Auth routes
    # ------------------------------------------------------------------
    @app.route("/login", methods=["GET", "POST"])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")

            officer = Officer.query.filter_by(username=username).first()
            if officer and officer.check_password(password):
                login_user(officer)
                flash(f"Welcome back, {officer.username}!", "success")
                next_page = request.args.get("next")
                return redirect(next_page or url_for("dashboard"))

            flash("Invalid username or password.", "danger")

        return render_template("login.html")

    @app.route("/logout")
    @login_required
    def logout():
        logout_user()
        flash("You have been logged out.", "info")
        return redirect(url_for("login"))

    # ------------------------------------------------------------------
    # Dashboard
    # ------------------------------------------------------------------
    @app.route("/")
    @login_required
    def dashboard():
        total = Violation.query.count()
        unpaid = Violation.query.filter_by(status=Violation.STATUS_UNPAID).count()
        paid = Violation.query.filter_by(status=Violation.STATUS_PAID).count()
        total_fine = db.session.query(db.func.sum(Violation.fine_amount)).scalar() or 0
        collected_fine = (
            db.session.query(db.func.sum(Violation.fine_amount))
            .filter(Violation.status == Violation.STATUS_PAID)
            .scalar()
            or 0
        )
        recent = Violation.query.order_by(Violation.created_at.desc()).limit(8).all()

        stats = {
            "total": total,
            "unpaid": unpaid,
            "paid": paid,
            "total_fine": total_fine,
            "collected_fine": collected_fine,
            "pending_fine": total_fine - collected_fine,
        }
        return render_template("dashboard.html", stats=stats, recent=recent)

    # ------------------------------------------------------------------
    # Add violation
    # ------------------------------------------------------------------
    @app.route("/add", methods=["GET", "POST"])
    @login_required
    def add_violation():
        if request.method == "POST":
            vehicle_number = request.form.get("vehicle_number", "").strip().upper()
            violation_type = request.form.get("violation_type", "").strip()
            location = request.form.get("location", "").strip()
            date_str = request.form.get("violation_date", "").strip()
            fine_amount = request.form.get("fine_amount", "").strip()

            errors = []
            if not vehicle_number:
                errors.append("Vehicle number is required.")
            if not violation_type:
                errors.append("Violation type is required.")
            if not location:
                errors.append("Location is required.")

            violation_date = None
            try:
                violation_date = datetime.strptime(date_str, "%Y-%m-%d").date()
            except ValueError:
                errors.append("A valid date is required.")

            try:
                fine_amount = float(fine_amount)
                if fine_amount <= 0:
                    errors.append("Fine amount must be greater than zero.")
            except ValueError:
                errors.append("Fine amount must be a number.")

            if errors:
                for e in errors:
                    flash(e, "danger")
                return render_template(
                    "add_violation.html",
                    violation_types=VIOLATION_TYPES,
                    form=request.form,
                )

            violation = Violation(
                vehicle_number=vehicle_number,
                violation_type=violation_type,
                location=location,
                violation_date=violation_date,
                fine_amount=fine_amount,
                status=Violation.STATUS_UNPAID,
                officer_id=current_user.id,
            )
            db.session.add(violation)
            db.session.commit()

            flash("Violation recorded successfully.", "success")
            return redirect(url_for("challan", challan_id=violation.challan_id))

        return render_template("add_violation.html", violation_types=VIOLATION_TYPES, form={})

    # ------------------------------------------------------------------
    # View / search history
    # ------------------------------------------------------------------
    @app.route("/history")
    @login_required
    def history():
        query = Violation.query

        vehicle_number = request.args.get("vehicle_number", "").strip()
        status = request.args.get("status", "").strip()
        violation_type = request.args.get("violation_type", "").strip()
        date_from = request.args.get("date_from", "").strip()
        date_to = request.args.get("date_to", "").strip()

        if vehicle_number:
            query = query.filter(Violation.vehicle_number.ilike(f"%{vehicle_number}%"))
        if status in (Violation.STATUS_PAID, Violation.STATUS_UNPAID):
            query = query.filter(Violation.status == status)
        if violation_type:
            query = query.filter(Violation.violation_type == violation_type)
        if date_from:
            try:
                query = query.filter(
                    Violation.violation_date >= datetime.strptime(date_from, "%Y-%m-%d").date()
                )
            except ValueError:
                pass
        if date_to:
            try:
                query = query.filter(
                    Violation.violation_date <= datetime.strptime(date_to, "%Y-%m-%d").date()
                )
            except ValueError:
                pass

        violations = query.order_by(Violation.violation_date.desc()).all()

        return render_template(
            "view_history.html",
            violations=violations,
            violation_types=VIOLATION_TYPES,
            filters=request.args,
        )

    # ------------------------------------------------------------------
    # Update status (Unpaid <-> Paid)
    # ------------------------------------------------------------------
    @app.route("/update_status/<int:violation_id>", methods=["POST"])
    @login_required
    def update_status(violation_id):
        violation = Violation.query.get_or_404(violation_id)

        if violation.status == Violation.STATUS_UNPAID:
            violation.mark_paid()
            flash(f"Challan {violation.challan_id[:8]} marked as Paid.", "success")
        else:
            violation.mark_unpaid()
            flash(f"Challan {violation.challan_id[:8]} marked as Unpaid.", "warning")

        db.session.commit()
        return redirect(request.referrer or url_for("history"))

    @app.route("/delete/<int:violation_id>", methods=["POST"])
    @login_required
    def delete_violation(violation_id):
        violation = Violation.query.get_or_404(violation_id)
        db.session.delete(violation)
        db.session.commit()
        flash("Violation record deleted.", "info")
        return redirect(url_for("history"))

    # ------------------------------------------------------------------
    # Digital challan (officer-facing, with QR code) + QR image
    # ------------------------------------------------------------------
    @app.route("/challan/<challan_id>")
    @login_required
    def challan(challan_id):
        violation = Violation.query.filter_by(challan_id=challan_id).first_or_404()
        public_url = f"{app.config['PUBLIC_BASE_URL']}{url_for('public_status', challan_id=challan_id)}"
        return render_template("challan.html", violation=violation, public_url=public_url)

    @app.route("/qrcode/<challan_id>.png")
    def qrcode_image(challan_id):
        violation = Violation.query.filter_by(challan_id=challan_id).first_or_404()
        public_url = f"{app.config['PUBLIC_BASE_URL']}{url_for('public_status', challan_id=violation.challan_id)}"

        img = qrcode.make(public_url, box_size=8, border=2)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        return send_file(buf, mimetype="image/png")

    # ------------------------------------------------------------------
    # Public vehicle-number lookup (no login required)
    # Citizen enters a vehicle number and sees all violations for it.
    # ------------------------------------------------------------------
    @app.route("/vehicle-status")
    def vehicle_status():
        vehicle_number = request.args.get("vehicle_number", "").strip().upper()
        violations = []
        searched = bool(vehicle_number)

        if vehicle_number:
            violations = (
                Violation.query.filter(Violation.vehicle_number == vehicle_number)
                .order_by(Violation.violation_date.desc())
                .all()
            )

        return render_template(
            "vehicle_status.html",
            vehicle_number=vehicle_number,
            violations=violations,
            searched=searched,
        )

    # ------------------------------------------------------------------
    # Public status page (no login required) - what the QR code opens
    # ------------------------------------------------------------------
    @app.route("/status/<challan_id>")
    def public_status(challan_id):
        violation = Violation.query.filter_by(challan_id=challan_id).first()
        if not violation:
            abort(404)
        return render_template("public_status.html", violation=violation)

    @app.errorhandler(404)
    def not_found(e):
        return render_template("404.html"), 404

    # ------------------------------------------------------------------
    # CLI helper: create tables + a default officer account
    # ------------------------------------------------------------------
    @app.cli.command("init-db")
    def init_db():
        """Create database tables and a default admin officer (admin / admin123)."""
        db.create_all()
        if not Officer.query.filter_by(username="admin").first():
            officer = Officer(username="admin", badge_number="ADMIN-001")
            officer.set_password("admin123")
            db.session.add(officer)
            db.session.commit()
            print("Created default officer -> username: admin, password: admin123")
        else:
            print("Database already initialized.")

    return app


app = create_app()

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        if not Officer.query.filter_by(username="admin").first():
            officer = Officer(username="admin", badge_number="ADMIN-001")
            officer.set_password("admin123")
            db.session.add(officer)
            db.session.commit()
            print("Default officer created -> username: admin, password: admin123")

    app.run(debug=True)
