from typing import Optional


ALLOWED_EMAIL_DOMAIN = "marathonmyanmar.com"


def is_authorized_user(email: Optional[str], email_verified: object) -> bool:
    if not email or email_verified is not True:
        return False

    local_part, separator, domain = email.strip().lower().rpartition("@")
    return bool(local_part and separator and domain == ALLOWED_EMAIL_DOMAIN)
