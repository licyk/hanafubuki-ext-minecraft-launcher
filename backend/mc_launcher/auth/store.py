"""The account list: who is selected, and each account's token."""

from __future__ import annotations

import threading
from typing import Any

from mc_launcher.errors import RpcError

from mc_launcher.auth import offline


class AccountStore:
    """The launcher's accounts, in its own settings and the system keychain."""

    def __init__(self, container) -> None:
        self.container = container
        self._lock = threading.RLock()

    def list_accounts(self) -> list[dict[str, Any]]:
        """Every account, without its secrets."""
        entries = self.container.settings.get("LoginMsJson")
        accounts: list[dict[str, Any]] = []
        if isinstance(entries, dict):
            for name, record in entries.items():
                if not isinstance(record, dict):
                    continue
                accounts.append(
                    {
                        "name": str(name),
                        "type": record.get("type") or "ms",
                        "uuid": record.get("uuid") or "",
                    }
                )
        legacy = self.container.settings.get_str("LoginLegacyName")
        if legacy:
            accounts.append(
                {
                    "name": legacy,
                    "type": "legacy",
                    "uuid": offline.offline_uuid(legacy),
                }
            )
        return accounts

    def names(self) -> list[dict[str, Any]]:
        return self.list_accounts()

    def current(self) -> dict[str, Any] | None:
        """The selected account, with the token the game needs."""
        accounts = self.list_accounts()
        if not accounts:
            return None
        selected = self.container.settings.get_str("LoginMsSelected")
        chosen = next((account for account in accounts if account["name"] == selected), accounts[0])
        token = self._token(chosen)
        return {**chosen, "accessToken": token}

    def _token(self, account: dict[str, Any]) -> str:
        if account["type"] == "legacy":
            return offline.offline_uuid(account["name"])
        try:
            value = self.container.host.credentials_get(account["name"], "accessToken")
        except RpcError:
            return ""
        return value or ""

    def select(self, name: str) -> None:
        self.container.settings.set("LoginMsSelected", name)

    def set_offline(self, name: str) -> dict[str, Any]:
        """Use an offline name; PCL remembers it for the next launch."""
        cleaned = (name or "").strip()
        if not cleaned:
            raise RpcError(-32602, "`name` is empty")
        self.container.settings.set("LoginLegacyName", cleaned)
        self.container.settings.set("LoginMsSelected", cleaned)
        self.container.settings.set("LoginType", 0)
        return {"name": cleaned, "uuid": offline.offline_uuid(cleaned), "type": "legacy"}

    def store(self, account: dict[str, Any], token: str = "") -> dict[str, Any]:
        """Record an account; its token goes to the keychain, never to settings."""
        name = str(account.get("name") or "").strip()
        if not name:
            raise RpcError(-32602, "`name` is empty")
        entries = self.container.settings.get("LoginMsJson")
        if not isinstance(entries, dict):
            entries = {}
        entries[name] = {
            "type": account.get("type") or "ms",
            "uuid": account.get("uuid") or "",
        }
        if token:
            self.container.host.credentials_set(name, "accessToken", token)
        if account.get("refreshToken"):
            self.container.host.credentials_set(name, "refreshToken", account["refreshToken"])
        self.container.settings.set("LoginMsJson", entries)
        self.container.settings.set("LoginMsSelected", name)
        return {"name": name}

    def remove(self, name: str) -> None:
        entries = self.container.settings.get("LoginMsJson")
        if isinstance(entries, dict) and entries.pop(name, None) is not None:
            self.container.settings.set("LoginMsJson", entries)
        try:
            self.container.host.credentials_delete(name, "accessToken")
            self.container.host.credentials_delete(name, "refreshToken")
        except RpcError:
            pass
