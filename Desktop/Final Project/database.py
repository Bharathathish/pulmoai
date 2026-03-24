# =============================================================================
# FILE: database.py
# PURPOSE: All database table definitions using SQLAlchemy ORM
#          Tables: User, Diagnosis, ChatbotLog
#
# INSTALL:
#   pip install flask-sqlalchemy flask-login werkzeug
# =============================================================================

from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db            = SQLAlchemy()
login_manager = LoginManager()


# =============================================================================
# TABLE 1: User
# =============================================================================

class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id         = db.Column(db.Integer, primary_key=True)
    name       = db.Column(db.String(120), nullable=False)
    email      = db.Column(db.String(150), unique=True, nullable=False)
    password   = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    diagnoses  = db.relationship('Diagnosis',   backref='user', lazy=True,
                                  cascade='all, delete-orphan')
    chat_logs  = db.relationship('ChatbotLog',  backref='user', lazy=True,
                                  cascade='all, delete-orphan')

    def set_password(self, raw):
        self.password = generate_password_hash(raw)

    def check_password(self, raw):
        return check_password_hash(self.password, raw)


# =============================================================================
# TABLE 2: Diagnosis
# =============================================================================

class Diagnosis(db.Model):
    __tablename__ = 'diagnoses'

    id           = db.Column(db.Integer, primary_key=True)
    user_id      = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    disease      = db.Column(db.String(100), nullable=False)
    display_name = db.Column(db.String(120), nullable=False)
    confidence   = db.Column(db.Float,       nullable=False)
    all_probs    = db.Column(db.String(200),  nullable=True)   # "12.3,5.1,2.0,75.4,5.2"
    patient_name = db.Column(db.String(120),  nullable=True)
    patient_age  = db.Column(db.String(20),   nullable=True)
    patient_id_  = db.Column(db.String(50),   nullable=True)
    scanned_at   = db.Column(db.DateTime,     default=datetime.utcnow)

    def probs_list(self):
        if self.all_probs:
            return [float(p) for p in self.all_probs.split(',')]
        return []

    def to_dict(self):
        return {
            'id'          : self.id,
            'disease'     : self.disease,
            'display_name': self.display_name,
            'confidence'  : round(self.confidence, 1),
            'all_probs'   : self.probs_list(),
            'patient_name': self.patient_name or '—',
            'patient_age' : self.patient_age  or '—',
            'patient_id'  : self.patient_id_  or '—',
            'scanned_at'  : self.scanned_at.strftime('%d %b %Y, %I:%M %p'),
        }


# =============================================================================
# TABLE 3: ChatbotLog
# =============================================================================

class ChatbotLog(db.Model):
    __tablename__ = 'chatbot_logs'

    id        = db.Column(db.Integer, primary_key=True)
    user_id   = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    question  = db.Column(db.Text,    nullable=False)
    answer    = db.Column(db.Text,    nullable=False)
    diagnosis = db.Column(db.String(100), nullable=True)
    asked_at  = db.Column(db.DateTime,   default=datetime.utcnow)


# =============================================================================
# Flask-Login loader
# =============================================================================

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))