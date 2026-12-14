import hmac
import re
import time
from collections import deque

TOKEN_HEADER = "x-sentinelx-control-token"
TIMESTAMP_HEADER = "x-sentinelx-timestamp-ms"
NONCE_HEADER = "x-sentinelx-nonce"

_NONCE_PATTERN = re.compile(r"^[A-Za-z0-9_-]{16,128}$")
_MAX_REMEMBERED_NONCES = 2048


class ControlAuth:
    """Bearer-token control-plane authentication with replay resistance.

    This authenticates host API callers only. It is not a replacement for
    authenticated/encrypted transport to a QNX target (see F-03 notes in
    docs/SECRETS_AND_CONFIGURATION.md). When no token is configured the
    authenticator is inert and the service must stay bound to loopback.
    """

    def __init__(self, token: str = "", max_age_s: float = 30.0) -> None:
        self._token = token
        self._max_age_s = max_age_s
        self._seen_nonces: set[str] = set()
        self._nonce_order: deque[str] = deque()

    @property
    def configured(self) -> bool:
        return bool(self._token)

    def verify(self, headers, now_ms: int | None = None) -> tuple[bool, str]:
        if not self.configured:
            return True, "auth_not_configured"
        normalized = {str(k).lower(): v for k, v in headers.items()}
        presented = normalized.get(TOKEN_HEADER, "")
        if not presented or not hmac.compare_digest(presented, self._token):
            return False, "invalid_control_token"
        now = int(time.time() * 1000) if now_ms is None else now_ms
        raw_ts = normalized.get(TIMESTAMP_HEADER, "")
        try:
            ts = int(raw_ts)
        except (TypeError, ValueError):
            return False, "invalid_control_timestamp"
        if abs(now - ts) > self._max_age_s * 1000:
            return False, "stale_control_timestamp"
        nonce = normalized.get(NONCE_HEADER, "")
        if not _NONCE_PATTERN.fullmatch(nonce):
            return False, "invalid_control_nonce"
        if nonce in self._seen_nonces:
            return False, "replayed_control_nonce"
        self._remember(nonce)
        return True, "ok"

    def verify_query_token(self, presented: str | None) -> bool:
        if not self.configured:
            return True
        return bool(presented) and hmac.compare_digest(presented, self._token)

    def _remember(self, nonce: str) -> None:
        self._seen_nonces.add(nonce)
        self._nonce_order.append(nonce)
        while len(self._nonce_order) > _MAX_REMEMBERED_NONCES:
            self._seen_nonces.discard(self._nonce_order.popleft())
