"""What the account services raise; errors.py maps each to an HTTP status."""


class AccountError(Exception):
    code = "account_error"


class NotFound(AccountError):
    code = "not_found"


class Conflict(AccountError):
    code = "conflict"


class InvalidInput(AccountError):
    code = "invalid_input"


class NotAllowed(AccountError):
    code = "forbidden"


class TwoFactorRequired(NotAllowed):
    code = "two_factor_required"


class ReauthFailed(NotAllowed):
    code = "reauth_failed"


class PasswordChangeRequired(NotAllowed):
    code = "password_change_required"


class AccountLocked(NotAllowed):
    code = "account_locked"


class LastAdmin(NotAllowed):
    code = "last_admin"


class SelfAction(NotAllowed):
    code = "self_action"


class TargetIsAdmin(NotAllowed):
    code = "target_is_admin"
