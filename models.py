import uuid
from datetime import datetime

from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class Officer(UserMixin, db.Model):
    """Traffic police officer / admin account used to log in to the panel."""

    __tablename__ = "officers"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    badge_number = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<Officer {self.username}>"


class Violation(db.Model):
    """A single traffic violation / challan record."""

    __tablename__ = "violations"

    STATUS_PAID = "Paid"
    STATUS_UNPAID = "Unpaid"

    id = db.Column(db.Integer, primary_key=True)
    challan_id = db.Column(
        db.String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4())
    )

    vehicle_number = db.Column(db.String(20), nullable=False, index=True)
    violation_type = db.Column(db.String(100), nullable=False)
    location = db.Column(db.String(150), nullable=False)
    violation_date = db.Column(db.Date, nullable=False)
    fine_amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(10), nullable=False, default=STATUS_UNPAID)

    officer_id = db.Column(db.Integer, db.ForeignKey("officers.id"))
    officer = db.relationship("Officer", backref=db.backref("violations", lazy=True))

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    paid_at = db.Column(db.DateTime, nullable=True)

    def mark_paid(self):
        self.status = self.STATUS_PAID
        self.paid_at = datetime.utcnow()

    def mark_unpaid(self):
        self.status = self.STATUS_UNPAID
        self.paid_at = None

    def to_dict(self):
        return {
            "id": self.id,
            "challan_id": self.challan_id,
            "vehicle_number": self.vehicle_number,
            "violation_type": self.violation_type,
            "location": self.location,
            "violation_date": self.violation_date.strftime("%Y-%m-%d"),
            "fine_amount": self.fine_amount,
            "status": self.status,
        }

    def __repr__(self):
        return f"<Violation {self.challan_id} {self.vehicle_number} {self.status}>"
