import re
from time import time

from flask import Blueprint, abort, request
from flask_jwt_extended import create_access_token, get_jwt, get_jwt_identity, jwt_required
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from .models import RevokedToken, User, db

auth = Blueprint("auth", __name__, url_prefix="/api/auth")
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
DUMMY_HASH = generate_password_hash("unused password")


def json_object():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400, "Expected a JSON object.")
    return data


def email_from(data):
    value = data.get("email")
    email = value.strip().lower() if isinstance(value, str) else ""
    if len(email) > 254 or not EMAIL.fullmatch(email):
        abort(400, "Enter a valid email address.")
    return email


def find_user(email):
    return db.session.scalar(db.select(User).where(User.email == email))


def current_user():
    user = db.session.get(User, int(get_jwt_identity()))
    if user is None:
        abort(401, "Please sign in again.")
    return user


def profile(user):
    return {**user.public(), "email": user.email}


def session_response(user):
    return {"user": profile(user), "token": create_access_token(identity=str(user.id))}


@auth.post("/register")
def register():
    data = json_object()
    email = email_from(data)
    name = data.get("name")
    password = data.get("password")
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
        abort(400, "Enter a name between 1 and 80 characters.")
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        abort(400, "Choose a password between 8 and 128 characters.")
    user = User(name=name.strip(), email=email, password_hash=generate_password_hash(password))
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        abort(409, "An account already uses that email address.")
    return session_response(user), 201


@auth.post("/login")
def login():
    data = json_object()
    user = find_user(email_from(data))
    password = data.get("password")
    if not isinstance(password, str) or len(password) > 128:
        abort(400, "Enter a valid password.")
    matches = check_password_hash(user.password_hash if user else DUMMY_HASH, password)
    if not matches or user is None:
        abort(401, "Email or password is incorrect.")
    return session_response(user)


@auth.get("/me")
@jwt_required()
def me():
    return {"user": profile(current_user())}


@auth.post("/logout")
@jwt_required()
def logout():
    token = get_jwt()
    db.session.execute(delete(RevokedToken).where(RevokedToken.expires < int(time())))
    if db.session.get(RevokedToken, token["jti"]) is None:
        db.session.add(RevokedToken(jti=token["jti"], expires=token["exp"]))
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
    return "", 204
