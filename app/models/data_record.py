import json
import os
import tempfile
from dataclasses import asdict
from pathlib import Path

from app.models.user_account import UserAccount


class DataRecord:
    """Persistência das contas em um arquivo JSON."""

    def __init__(self, path):
        self._path = Path(path)
        self._accounts = self._read()

    def get(self, bank_account_id):
        return self._accounts.get(bank_account_id)

    def find_by_email(self, email):
        return next((a for a in self._accounts.values() if a.email == email), None)

    def save(self, *accounts):
        """Grava todas as contas informadas de uma só vez, ou nenhuma em caso de falha."""
        self._commit(self._accounts | {a.bank_account_id: a for a in accounts})

    def delete(self, bank_account_id):
        self._commit({k: a for k, a in self._accounts.items() if k != bank_account_id})

    def _read(self):
        if not self._path.exists():
            return {}
        records = json.loads(self._path.read_text(encoding='utf-8'))
        return {r['bank_account_id']: UserAccount(**r) for r in records}

    def _commit(self, accounts):
        # A memória só muda depois que o arquivo foi substituído por completo.
        self._write([asdict(a) for a in accounts.values()])
        self._accounts = accounts

    def _write(self, records):
        self._path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_path = tempfile.mkstemp(dir=self._path.parent, suffix='.tmp')
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as file:
                json.dump(records, file, ensure_ascii=False, indent=2)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temp_path, self._path)
        except BaseException:
            os.unlink(temp_path)
            raise
