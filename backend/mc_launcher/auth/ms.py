"""Microsoft login by device code: the flow PCL uses, step by step."""

from __future__ import annotations

import json
import threading
import time
import urllib.parse
from typing import Any

from hanafubuki_extension import REQUEST_FAILED, RpcError

DEVICE_CODE = "https://login.microsoftonline.com/consumers/oauth2/v2.0/devicecode"
TOKEN = "https://login.microsoftonline.com/consumers/oauth2/v2.0/token"
XBL = "https://user.auth.xboxlive.com/user/authenticate"
XSTS = "https://xsts.auth.xboxlive.com/xsts/authorize"
MC_LOGIN = "https://api.minecraftservices.com/authentication/login_with_xbox"
MC_PROFILE = "https://api.minecraftservices.com/minecraft/profile"
SCOPE = "XboxLive.signin offline_access"

XSTS_ERRORS = {
    "2148916227": "该账号已被 Xbox Live 封禁。",
    "2148916233": "该账号尚未注册 Xbox，请先在 Xbox 官网创建档案。",
    "2148916235": "Xbox Live 在该账号所在地区不可用。",
    "2148916238": "该账号的年龄不足以使用 Xbox Live，需由成人添加家庭成员。",
}

_FLOWS: dict[str, dict[str, Any]] = {}
_LOCK = threading.RLock()


def client_id(container) -> str:
    """The Azure application id: the user's own, else the one PCL ships."""
    configured = container.settings.get_str("MicrosoftClientId")
    if configured:
        return configured
    return "00000000402b5328"


def begin(container) -> dict[str, Any]:
    """Ask Microsoft for a device code and remember the flow."""
    body = urllib.parse.urlencode({"client_id": client_id(container), "scope": SCOPE})
    try:
        answer = container.http.fetch_json(DEVICE_CODE, body=body, method="POST")
    except Exception as error:  # noqa: BLE001 - reported to the page
        raise RpcError(REQUEST_FAILED, container.text("errors.msStart", error=error)) from error
    if not isinstance(answer, dict) or not answer.get("device_code"):
        raise RpcError(REQUEST_FAILED, container.text("errors.msStart", error=answer))
    flow = str(answer.get("device_code"))
    with _LOCK:
        _FLOWS[flow] = {
            "interval": float(answer.get("interval") or 5),
            "expires": time.time() + float(answer.get("expires_in") or 900),
            "created": time.time(),
        }
    return {
        "flow": flow,
        "userCode": answer.get("user_code") or "",
        "verificationUri": answer.get("verification_uri") or "",
        "expiresIn": answer.get("expires_in") or 900,
        "interval": answer.get("interval") or 5,
        "message": answer.get("message") or "",
    }


def poll(container, flow: str) -> dict[str, Any]:
    """One attempt at the token endpoint: pending, slow down, done or failed."""
    with _LOCK:
        state = _FLOWS.get(flow)
    if state is None:
        return {"state": "failed", "error": container.text("errors.msFlowMissing")}
    if time.time() > state["expires"]:
        with _LOCK:
            _FLOWS.pop(flow, None)
        return {"state": "failed", "error": container.text("errors.msExpired")}
    body = urllib.parse.urlencode(
        {
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
            "client_id": client_id(container),
            "device_code": flow,
        }
    )
    try:
        answer = container.http.fetch_json(TOKEN, body=body, method="POST")
    except Exception as error:  # noqa: BLE001 - a network error is retried by the page
        return {"state": "pending", "error": str(error)}
    if not isinstance(answer, dict):
        return {"state": "pending"}
    error_code = answer.get("error")
    if error_code == "authorization_pending":
        return {"state": "pending"}
    if error_code == "slow_down":
        with _LOCK:
            state["interval"] = float(answer.get("interval") or state["interval"] + 5)
        return {"state": "pending", "interval": state["interval"]}
    if error_code:
        with _LOCK:
            _FLOWS.pop(flow, None)
        return {"state": "failed", "error": answer.get("error_description") or error_code}
    try:
        profile = _exchange(container, str(answer.get("access_token") or ""))
    except RpcError as error:
        with _LOCK:
            _FLOWS.pop(flow, None)
        return {"state": "failed", "error": error.message}
    with _LOCK:
        _FLOWS.pop(flow, None)
    container.accounts.store(
        {
            "name": profile["name"],
            "uuid": profile["uuid"],
            "type": "ms",
            "refreshToken": answer.get("refresh_token") or "",
        },
        token=profile["accessToken"],
    )
    return {"state": "done", "name": profile["name"], "uuid": profile["uuid"]}


def _exchange(container, ms_token: str) -> dict[str, str]:
    """OAuth token to Minecraft token: Xbox Live, XSTS, then Minecraft services."""
    xbl = container.http.fetch_json(
        XBL,
        body=json.dumps(
            {
                "Properties": {"AuthMethod": "RPS", "SiteName": "user.auth.xboxlive.com", "RpsTicket": "d=" + ms_token},
                "RelyingParty": "http://auth.xboxlive.com",
                "TokenType": "JWT",
            }
        ),
        method="POST",
    )
    xbl_token = (xbl or {}).get("Token")
    if not xbl_token:
        raise RpcError(REQUEST_FAILED, container.text("errors.msXbl"))
    xsts = container.http.fetch_json(
        XSTS,
        body=json.dumps(
            {
                "Properties": {"SandboxId": "RETAIL", "UserTokens": [xbl_token]},
                "RelyingParty": "rp://api.minecraftservices.com/",
                "TokenType": "JWT",
            }
        ),
        method="POST",
    )
    if isinstance(xsts, dict) and xsts.get("XErr"):
        message = XSTS_ERRORS.get(str(xsts["XErr"]))
        raise RpcError(REQUEST_FAILED, message or container.text("errors.msXsts", code=xsts["XErr"]))
    xsts_token = (xsts or {}).get("Token")
    claims = ((xsts or {}).get("DisplayClaims") or {}).get("xui") or [{}]
    uhs = str((claims[0] or {}).get("uhs") or "")
    if not xsts_token or not uhs:
        raise RpcError(REQUEST_FAILED, container.text("errors.msXsts", code=""))
    login = container.http.fetch_json(
        MC_LOGIN,
        body=json.dumps({"identityToken": f"XBL3.0 x={uhs};{xsts_token}"}),
        method="POST",
    )
    access = (login or {}).get("access_token")
    if not access:
        raise RpcError(REQUEST_FAILED, container.text("errors.msMinecraft"))
    profile = container.http.fetch_json(
        MC_PROFILE, headers={"Authorization": "Bearer " + str(access)}
    )
    if not isinstance(profile, dict) or not profile.get("name"):
        raise RpcError(REQUEST_FAILED, container.text("errors.msProfile"))
    return {
        "name": str(profile.get("name")),
        "uuid": str(profile.get("id")),
        "accessToken": str(access),
    }
