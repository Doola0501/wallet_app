class WalletError(Exception):
    """Base class: every expected business error. Presentation shows str(e)."""

class ValidationError(WalletError): pass
class InvalidAmount(ValidationError): pass
class UserNotFound(WalletError): pass
class UserAlreadyExists(WalletError): pass
class AuthenticationError(WalletError): pass
class AccountLocked(WalletError): pass
class InsufficientFunds(WalletError): pass
class DailyLimitExceeded(WalletError): pass
class SelfTransfer(WalletError): pass
class StorageError(WalletError): pass
class PotError(WalletError): pass
