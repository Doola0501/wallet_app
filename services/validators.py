import re
from domain.exceptions import InvalidAmount, ValidationError
from domain.money import Money

PHONE_RE = re.compile(r"^01[0125]\d{8}$")          # Egyptian mobile numbers
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_name(name: str) -> str:
    name = name.strip()
    if len(name) < 2:
        raise ValidationError("Name must be at least 2 characters")
    return name


def validate_phone(phone: str) -> str:
    phone = phone.strip()
    if not PHONE_RE.match(phone):
        raise ValidationError("Phone must be an Egyptian mobile number, e.g. 01012345678")
    return phone


def validate_email(email: str) -> str:
    email = email.strip()
    if not EMAIL_RE.match(email):
        raise ValidationError("Invalid email address")
    return email


def validate_password(password: str) -> str:
    if len(password) < 8 or password.isalpha() or password.isdigit():
        raise ValidationError("Password must be 8+ characters and mix letters and digits")
    return password


def parse_positive_amount(text: str) -> Money:
    amount = Money.parse(text)
    if not amount.is_positive():
        raise InvalidAmount("Amount must be greater than zero")
    return amount
