from django.conf import settings
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.utils.crypto import constant_time_compare
from django.utils.http import base36_to_int


EMAIL_VERIFICATION_TIMEOUT_SECONDS = 15 * 60


class EmailVerificationTokenGenerator(PasswordResetTokenGenerator):
    def check_token(self, user, token):
        if not (user and token):
            return False

        try:
            timestamp_base36, _ = token.split("-")
            timestamp = base36_to_int(timestamp_base36)
        except ValueError:
            return False

        for secret in [self.secret, *self.secret_fallbacks]:
            if constant_time_compare(
                self._make_token_with_timestamp(user, timestamp, secret),
                token,
            ):
                break
        else:
            return False

        elapsed_seconds = self._num_seconds(self._now()) - timestamp
        return elapsed_seconds <= EMAIL_VERIFICATION_TIMEOUT_SECONDS


email_verification_token_generator = EmailVerificationTokenGenerator()
