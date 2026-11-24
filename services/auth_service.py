from datetime import datetime, timedelta, timezone
from domain.exceptions import (AccountLocked, AuthenticationError, UserAlreadyExists,
                               UserNotFound)
from domain.models import User, Wallet
from . import validators as v
from .security import hash_password, new_salt, verify_password

MAX_ATTEMPTS = 3
LOCK_MINUTES = 5


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AuthService:
    def __init__(self, users, wallets, uow, clock=utcnow):
        self.users, self.wallets, self.uow, self.clock = users, wallets, uow, clock

    def register(self, name, phone, email, password) -> User:
        name, phone = v.validate_name(name), v.validate_phone(phone)
        email, password = v.validate_email(email), v.validate_password(password)
        if self.users.by_phone(phone):
            raise UserAlreadyExists("This phone number is already registered")
        if self.users.by_email(email):
            raise UserAlreadyExists("This email is already registered")
        salt = new_salt()
        user = User(name, phone, email, hash_password(password, salt), salt)
        self.users.add(user)
        self.wallets.add(Wallet(user.id))     # one wallet per user, created together
        self.uow.commit()
        return user

    def login(self, phone, password) -> User:
        user = self.users.by_phone(phone.strip())
        if user is None:
            raise AuthenticationError("Invalid phone or password")
        now = self.clock()
        if user.locked_until and now < datetime.fromisoformat(user.locked_until):
            raise AccountLocked("Account temporarily locked. Try again later")
        if not verify_password(password, user.salt, user.password_hash):
            user.failed_attempts += 1
            if user.failed_attempts >= MAX_ATTEMPTS:
                user.locked_until = (now + timedelta(minutes=LOCK_MINUTES)).isoformat()
                user.failed_attempts = 0
            self.uow.commit()
            raise AuthenticationError("Invalid phone or password")
        user.failed_attempts, user.locked_until = 0, None
        self.uow.commit()
        return user

    def update_profile(self, user_id, name=None, email=None) -> User:
        user = self._get(user_id)
        if name is not None:
            user.name = v.validate_name(name)
        if email is not None:
            email = v.validate_email(email)
            other = self.users.by_email(email)
            if other and other.id != user.id:
                raise UserAlreadyExists("This email is already registered")
            user.email = email
        self.uow.commit()
        return user

    def change_password(self, user_id, old, new) -> None:
        user = self._get(user_id)
        if not verify_password(old, user.salt, user.password_hash):
            raise AuthenticationError("Current password is incorrect")
        v.validate_password(new)
        user.salt = new_salt()
        user.password_hash = hash_password(new, user.salt)
        self.uow.commit()

    def _get(self, user_id) -> User:
        user = self.users.get(user_id)
        if user is None:
            raise UserNotFound("User not found")
        return user
