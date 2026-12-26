import secrets
import time
from threading import Lock

SESSION_SECONDS = 3600


class SessionStore:
    """Sessões em memória: cada identificador pertence a uma única conta."""

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._sessions = {}
        self._lock = Lock()

    def create(self, account_id):
        session_id = secrets.token_urlsafe(32)
        now = self._clock()
        with self._lock:
            self._sessions = {k: s for k, s in self._sessions.items() if s[1] > now}
            self._sessions[session_id] = (account_id, now + SESSION_SECONDS)
        return session_id

    def account_id(self, session_id):
        account_id, expires_at = self._sessions.get(session_id, (None, 0))
        return account_id if expires_at > self._clock() else None

    def revoke(self, session_id):
        with self._lock:
            self._sessions.pop(session_id, None)

    def revoke_account(self, account_id):
        with self._lock:
            self._sessions = {k: s for k, s in self._sessions.items() if s[0] != account_id}
