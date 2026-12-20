#!/usr/bin/env python3
"""Small local client for the public/guest Trendyol Go grocery endpoints.

Uses only Python's standard library. It does not log in, request an OTP,
place an order, or handle payment data.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path


DISCOVERY = "https://api.tgoapis.com/localcommerce-atlas-grocery-discovery-service"
CHECKOUT = "https://api.tgoapis.com/localcommerce-atlas-grocery-checkout-service"
MEMBER = "https://memberpublic-sdc.trendyolgo.com/localcommerce-member-login-app-service"


class ApiError(RuntimeError):
    def __init__(self, status: int, payload: object):
        super().__init__(f"HTTP {status}: {payload}")
        self.status = status
        self.payload = payload


class TgoClient:
    def __init__(self) -> None:
        self.device_id = str(uuid.uuid4())
        self.common_headers = {
            "Accept": "application/json",
            "User-Agent": "TrendyolGo/366",
            "platform": "ANDROID",
            "channel-id": "1",
            "storefrontId": "1",
            "countryCode": "tr",
            "language": "tr",
            "x-deviceid": self.device_id,
        }

    def request(
        self,
        url: str,
        *,
        method: str = "GET",
        params: dict[str, object] | None = None,
        body: dict[str, object] | None = None,
        headers: dict[str, str] | None = None,
    ) -> object:
        if params:
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
        merged = {**self.common_headers, **(headers or {})}
        raw_body = None
        if body is not None:
            raw_body = json.dumps(body).encode("utf-8")
            merged["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=raw_body, headers=merged, method=method)
        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                raw = response.read().decode("utf-8", "replace")
                return json.loads(raw) if raw.strip() else {}
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", "replace")
            try:
                payload: object = json.loads(raw)
            except json.JSONDecodeError:
                payload = raw
            raise ApiError(exc.code, payload) from exc

    def homepage(self, lat: float, lon: float, city_id: int) -> dict[str, object]:
        result = self.request(
            f"{DISCOVERY}/homepage",
            params={
                "lat": lat,
                "lon": lon,
                "storeType": "WATER",
                "hasOrder": "false",
                "waterHasOrder": "false",
                "instantHasOrder": "false",
                "scheduledHasOrder": "false",
                "hasMealOrder": "false",
                "isDynamicServiceWidgetActive": 1,
                "promotedSort": "true",
                "cityId": city_id,
                "loyaltyWidgetVersion": 1,
                "isStoreDetailRedesignNewVersion": "true",
                "homeServiceIconABEnabled": "true",
            },
            headers={"X-Grocery-Homepage-Widget-Version": "2"},
        )
        assert isinstance(result, dict)
        return result

    def stores(self, lat: float, lon: float, city_id: int) -> list[dict[str, object]]:
        value = self.homepage(lat, lon, city_id).get("stores") or []
        return value if isinstance(value, list) else []

    def search(self, lat: float, lon: float, city_id: int, query: str) -> dict[str, object]:
        stores = self.stores(lat, lon, city_id)
        store_ids = [str(store["id"]) for store in stores if store.get("id")]
        if not store_ids:
            raise RuntimeError("Bu konum için su mağazası bulunamadı.")
        result = self.request(
            f"{DISCOVERY}/instant-delivery/search",
            params={"storeIds": ",".join(store_ids), "q": query},
        )
        assert isinstance(result, dict)
        return {"stores": stores, "search": result}

    def guest_token(self) -> str:
        result = self.request(f"{MEMBER}/auth/token/guest")
        if not isinstance(result, dict) or not result.get("guestToken"):
            raise RuntimeError("Guest token alınamadı.")
        return str(result["guestToken"])

    def prepare_order(
        self, lat: float, lon: float, city_id: int,
        store_id: str, content_id: int, quantity: int,
    ) -> dict[str, object]:
        """Validate a selection against discovery; does not modify any cart."""
        if quantity < 1:
            raise RuntimeError("Adet en az 1 olmalı.")
        discovery = self.search(lat, lon, city_id, "damacana")
        store = next((s for s in discovery["stores"] if str(s.get("id")) == store_id), None)
        if store is None:
            raise RuntimeError("Seçilen mağaza bu konuma hizmet vermiyor.")
        if store.get("storeStatus", {}).get("status") != "OPEN":
            raise RuntimeError("Seçilen mağaza şu an açık değil.")
        products = [p for group in discovery["search"].get("items", [])
                    for p in group.get("products", [])
                    if str(p.get("storeId")) == store_id and p.get("contentId") == content_id]
        if not products:
            raise RuntimeError("Seçilen ürün güncel arama sonucunda bulunamadı.")
        product = products[0]
        price = product.get("price", {})
        unit_price = price.get("discountedPrice", price.get("salePrice"))
        if unit_price is None or Decimal(str(unit_price)) <= 0:
            raise RuntimeError("Ürünün geçerli fiyatı bulunamadı.")
        return {
            "checkedAt": datetime.now(timezone.utc).isoformat(),
            "status": "SELECTION_VERIFIED_CHECKOUT_PENDING",
            "cartModified": False,
            "orderPlaced": False,
            "location": {"lat": lat, "lon": lon, "cityId": city_id},
            "store": {"id": store_id, "name": store["name"],
                      "status": store["storeStatus"],
                      "estimatedDelivery": store.get("averageDeliveryInterval")},
            "product": {key: product.get(key) for key in (
                "contentId", "productCode", "merchantId", "listingId", "title", "description")},
            "quantity": quantity,
            "currency": "TRY",
            "unitPrice": unit_price,
            "productSubtotal": float(Decimal(str(unit_price)) * quantity),
            "deliveryFee": None,
            "finalTotal": None,
            "checkoutPending": ["authenticatedSession", "exactDeliveryAddress",
                                "cartAvailabilityAndPrice", "paymentOptions", "finalTotal", "userApproval"],
        }

    def guest_cart(self) -> dict[str, object]:
        token = self.guest_token()
        auth = {
            "authorization": f"bearer {token}",
            "tgo-token": token,
            "token": token,
        }
        result = self.request(f"{CHECKOUT}/carts", headers=auth)
        assert isinstance(result, dict)
        return result


def save_or_print(data: object, output: str | None) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=2)
    if output:
        path = Path(output)
        path.write_text(text + "\n", encoding="utf-8")
        print(f"Kaydedildi: {path.resolve()}")
    else:
        print(text)


def add_location_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--lat", type=float, required=True, help="Enlem")
    parser.add_argument("--lon", type=float, required=True, help="Boylam")
    parser.add_argument("--city-id", type=int, default=34, help="Şehir ID (İstanbul: 34)")
    parser.add_argument("--output", help="JSON çıktı dosyası")


def main() -> int:
    parser = argparse.ArgumentParser(description="Yerel Trendyol Go su/market API istemcisi")
    commands = parser.add_subparsers(dest="command", required=True)

    stores_parser = commands.add_parser("stores", help="Konumdaki su mağazalarını getir")
    add_location_args(stores_parser)

    search_parser = commands.add_parser("search", help="Konumdaki ürünleri ara")
    add_location_args(search_parser)
    search_parser.add_argument("--query", "-q", default="damacana")

    cart_parser = commands.add_parser("guest-cart", help="Anonim boş sepet akışını doğrula")
    cart_parser.add_argument("--output", help="JSON çıktı dosyası")

    prepare_parser = commands.add_parser("prepare-order", help="Ürün ve adedi doğrula; sepeti değiştirme")
    add_location_args(prepare_parser)
    prepare_parser.add_argument("--store-id", required=True)
    prepare_parser.add_argument("--content-id", type=int, required=True)
    prepare_parser.add_argument("--quantity", type=int, required=True)

    args = parser.parse_args()
    client = TgoClient()
    try:
        if args.command == "stores":
            result = client.stores(args.lat, args.lon, args.city_id)
        elif args.command == "search":
            result = client.search(args.lat, args.lon, args.city_id, args.query)
        elif args.command == "prepare-order":
            result = client.prepare_order(args.lat, args.lon, args.city_id,
                                          args.store_id, args.content_id, args.quantity)
        else:
            result = client.guest_cart()
        save_or_print(result, args.output)
        return 0
    except (ApiError, RuntimeError, urllib.error.URLError) as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
