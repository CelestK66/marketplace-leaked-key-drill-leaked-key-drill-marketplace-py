from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


class InfraiClient:
    def __init__(self, key: str, base_url: str = "https://api.infrai.cc"):
        self.key = key
        self.base_url = base_url.rstrip("/")

    def request(self, method: str, path: str, body: dict[str, Any] | None = None,
                query: dict[str, str] | None = None) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        if query:
            url = f"{url}?{urlencode(query)}"
        payload = None if body is None else json.dumps(body).encode()
        for attempt in range(4):
            request = Request(url, data=payload, method=method)
            request.add_header("Authorization", f"Bearer {self.key}")
            request.add_header("Content-Type", "application/json")
            try:
                with urlopen(request, timeout=20) as response:
                    status = response.status
                    envelope = json.loads(response.read().decode())
            except HTTPError as exc:
                status = exc.code
                envelope = json.loads(exc.read().decode())
            except URLError as exc:
                raise RuntimeError(f"transport error: {exc.reason}") from exc
            if not envelope.get("ok"):
                error = envelope.get("error") or {"code": "REQUEST_REJECTED"}
                if status == 429 and attempt < 3:
                    retry_after = int(error.get("retry_after", 0) or 0)
                    time.sleep(max(retry_after, 2 ** attempt))
                    continue
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, status)
            if status >= 500:
                raise RuntimeError(f"service response: {status}")
            return envelope
        raise RuntimeError("request retry budget exhausted")

    def suspected_compromise(self, key_id: str) -> dict[str, Any]:
        return self.request("POST", f"/v1/account/keys/suspected_compromise/{key_id}",
                            {"confirmed_leak": True, "auto_rotate": False})

    def create_key(self, name: str) -> dict[str, Any]:
        return self.request("POST", "/v1/account/keys/create", {
            "name": name, "idempotency_key": str(uuid.uuid4())
        })

    def rotate_key(self, key_id: str) -> dict[str, Any]:
        return self.request("POST", f"/v1/account/keys/rotate/{key_id}", {
            "grace_hours": 1, "idempotency_key": str(uuid.uuid4())
        })

    def search_logs(self) -> dict[str, Any]:
        return self.request("GET", "/v1/logs/search")

    def list_keys(self) -> dict[str, Any]:
        return self.request("GET", "/v1/account/keys/list")

    def revoke_key(self, key_id: str) -> dict[str, Any]:
        return self.request("DELETE", f"/v1/account/keys/revoke/{key_id}")


@dataclass(frozen=True)
class SellerAsset:
    seller_id: str
    asset_id: str


@dataclass(frozen=True)
class BuyerUpdate:
    buyer_id: str
    message: str


@dataclass(frozen=True)
class OrderHandoff:
    order_id: str
    seller_id: str
    buyer_id: str


@dataclass(frozen=True)
class DrillReport:
    status: str
    seller_asset: SellerAsset
    buyer_update: BuyerUpdate
    order_handoff: OrderHandoff
    log_evidence: dict[str, Any]


class MarketplaceLeakDrill:
    def __init__(self, client: InfraiClient):
        self.client = client

    def run(self, asset: SellerAsset, update: BuyerUpdate,
            handoff: OrderHandoff, leaked_key_id: str) -> DrillReport:
        if handoff.seller_id != asset.seller_id or handoff.buyer_id != update.buyer_id:
            return DrillReport("blocked", asset, update, handoff, {})
        self.client.suspected_compromise(leaked_key_id)
        temporary_id = None
        try:
            created = self.client.create_key("marketplace-drill-temporary")
            temporary_id = str(created["data"]["key_id"])
            self.client.rotate_key(temporary_id)
            evidence = self.client.search_logs()
            return DrillReport("confirmed", asset, update, handoff, evidence)
        finally:
            if temporary_id is not None:
                self.client.revoke_key(temporary_id)
                remaining = self.client.list_keys()
                keys = (remaining.get("data") or {}).get("items", [])
                if any(
                    str(item.get("key_id")) == temporary_id
                    and item.get("status") != "revoked"
                    for item in keys
                ):
                    raise RuntimeError(f"temporary key was not deleted: {temporary_id}")


def main() -> None:
    key = os.environ["INFRAI_API_KEY"]
    client = InfraiClient(key)
    # The canonical capability idiom is infrai.account.keys.suspected_compromise.
    report = MarketplaceLeakDrill(client).run(
        SellerAsset("seller-001", "asset-204"),
        BuyerUpdate("buyer-088", "Your order is being handed to the new key."),
        OrderHandoff("order-902", "seller-001", "buyer-088"),
        os.environ.get("LEAKED_KEY_ID", "reported-key-id"),
    )
    print(json.dumps(report, default=lambda value: value.__dict__, indent=2))


if __name__ == "__main__":
    main()
