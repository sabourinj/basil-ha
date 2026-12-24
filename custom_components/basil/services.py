"""Actions for automations and scripts: stock, barcodes, chores, recipes, the shopping list and Basil's objects.

Each takes an optional config_entry_id; with one Basil set up it can be left out. The account's module
access still applies: Basil refuses what the service account may not do, and the action says so.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util

from .api import BasilError, BasilForbidden
from .const import CONF_CHORE_DONE_BY, DEFAULT_CHORE_DONE_BY, DOMAIN, DONE_BY_ASSIGNED
from .coordinator import BasilCoordinator

_LOGGER = logging.getLogger(__name__)

ATTR_ENTRY = "config_entry_id"

# The objects add_object, update_object and delete_object may name
OBJECT_TYPES = (
    "products", "product_barcodes", "product_groups", "locations", "quantity_units", "quantity_unit_conversions",
    "shopping_list", "shopping_lists", "shopping_locations", "recipes", "recipes_pos", "recipes_nestings",
    "meal_plan", "meal_plan_sections", "chores", "userfields", "userentities", "userobjects",
)
TRANSACTION_TYPES = ("consume", "purchase", "inventory-correction", "product-opened")
SCAN_MODES = ("add", "consume", "open", "lookup")

_BASE = {vol.Optional(ATTR_ENTRY): cv.string}
_ID = vol.All(vol.Coerce(int), vol.Range(min=1))
_AMOUNT = vol.All(vol.Coerce(float), vol.Range(min=0, min_included=False))
_DATE = cv.date


def _schema(fields: dict) -> vol.Schema:
    return vol.Schema({**_BASE, **fields})


SCHEMAS: dict[str, vol.Schema] = {
    "add_product_to_stock": _schema({
        vol.Required("product_id"): _ID,
        vol.Required("amount"): _AMOUNT,
        vol.Optional("price"): vol.Coerce(float),
        vol.Optional("best_before_date"): _DATE,
        vol.Optional("location_id"): _ID,
    }),
    "consume_product_from_stock": _schema({
        vol.Required("product_id"): _ID,
        vol.Required("amount"): _AMOUNT,
        vol.Optional("spoiled", default=False): cv.boolean,
        vol.Optional("transaction_type", default="consume"): vol.In(TRANSACTION_TYPES),
        vol.Optional("allow_subproduct_substitution", default=False): cv.boolean,
    }),
    "open_product": _schema({
        vol.Required("product_id"): _ID,
        vol.Required("amount"): _AMOUNT,
        vol.Optional("allow_subproduct_substitution", default=False): cv.boolean,
    }),
    "inventory_product": _schema({
        vol.Required("product_id"): _ID,
        vol.Required("new_amount"): vol.All(vol.Coerce(float), vol.Range(min=0)),
        vol.Optional("best_before_date"): _DATE,
        vol.Optional("location_id"): _ID,
        vol.Optional("price"): vol.Coerce(float),
    }),
    "scan_barcode": _schema({
        vol.Required("barcode"): vol.All(cv.string, vol.Length(min=1)),
        vol.Required("mode"): vol.In(SCAN_MODES),
        vol.Optional("amount", default=1): _AMOUNT,
        vol.Optional("price"): vol.Coerce(float),
        vol.Optional("best_before_date"): _DATE,
        vol.Optional("spoiled", default=False): cv.boolean,
    }),
    "execute_chore": _schema({
        vol.Required("chore_id"): _ID,
        vol.Optional("done_by"): _ID,
        vol.Optional("skipped", default=False): cv.boolean,
    }),
    "reschedule_chore": _schema({
        vol.Required("chore_id"): _ID,
        vol.Optional("rescheduled_date"): cv.datetime,
        vol.Optional("assigned_to"): _ID,
    }),
    "consume_recipe": _schema({vol.Required("recipe_id"): _ID}),
    "add_missing_products_to_shopping_list": _schema({vol.Optional("list_id", default=1): _ID}),
    "remove_product_in_shopping_list": _schema({
        vol.Required("product_id"): _ID,
        vol.Required("amount"): _AMOUNT,
        vol.Optional("list_id", default=1): _ID,
    }),
    "add_object": _schema({
        vol.Required("entity_type"): vol.In(OBJECT_TYPES),
        vol.Required("data"): dict,
    }),
    "update_object": _schema({
        vol.Required("entity_type"): vol.In(OBJECT_TYPES),
        vol.Required("object_id"): _ID,
        vol.Required("data"): dict,
    }),
    "delete_object": _schema({
        vol.Required("entity_type"): vol.In(OBJECT_TYPES),
        vol.Required("object_id"): _ID,
    }),
}


def _coordinator(hass: HomeAssistant, call: ServiceCall) -> BasilCoordinator:
    entries = [e for e in hass.config_entries.async_entries(DOMAIN) if e.state is ConfigEntryState.LOADED]
    wanted = call.data.get(ATTR_ENTRY)
    if wanted:
        entries = [e for e in entries if e.entry_id == wanted]
        if not entries:
            raise ServiceValidationError(f"No Basil set up as {wanted}")
    if not entries:
        raise ServiceValidationError("Basil isn't set up")
    if len(entries) > 1:
        raise ServiceValidationError("More than one Basil is set up: say which with config_entry_id")
    return entries[0].runtime_data


def _clean(body: dict[str, Any]) -> dict[str, Any]:
    return {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in body.items() if v is not None}


def _done_by(coordinator: BasilCoordinator, chore_id: int) -> int | None:
    if coordinator.config_entry.options.get(CONF_CHORE_DONE_BY, DEFAULT_CHORE_DONE_BY) != DONE_BY_ASSIGNED:
        return None  # the service account
    chore = next((c for c in coordinator.data.chores if c["id"] == chore_id), None)
    return chore["assigned_id"] if chore else None


def _found(details: dict, barcode: str, mode: str) -> dict[str, Any]:
    product = details.get("product") or {}
    unit = details.get("quantity_unit_stock") or {}
    return {
        "mode": mode,
        "barcode": barcode,
        "product_id": product.get("id"),
        "name": product.get("name"),
        "amount": details.get("stock_amount"),
        "amount_opened": details.get("stock_amount_opened"),
        "unit": unit.get("name"),
        "unit_plural": unit.get("name_plural"),
        "best_before_date": details.get("next_due_date"),
    }


async def _handle(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    coordinator = _coordinator(hass, call)
    api = coordinator.api
    d = call.data
    response: ServiceResponse = None
    try:
        match call.service:
            case "add_product_to_stock":
                await api.stock_action(d["product_id"], "add", _clean({
                    "amount": d["amount"], "price": d.get("price"), "best_before_date": d.get("best_before_date"),
                    "location_id": d.get("location_id"),
                }))
            case "consume_product_from_stock":
                await api.stock_action(d["product_id"], "consume", {
                    "amount": d["amount"], "spoiled": d["spoiled"], "transaction_type": d["transaction_type"],
                    "allow_subproduct_substitution": d["allow_subproduct_substitution"],
                })
                if d["transaction_type"] == "consume":
                    await _finish_leftover(api, await api.product_details(d["product_id"]))
            case "open_product":
                await api.stock_action(d["product_id"], "open", {
                    "amount": d["amount"], "allow_subproduct_substitution": d["allow_subproduct_substitution"],
                })
            case "inventory_product":
                await api.stock_action(d["product_id"], "inventory", _clean({
                    "new_amount": d["new_amount"], "best_before_date": d.get("best_before_date"),
                    "location_id": d.get("location_id"), "price": d.get("price"),
                }))
            case "scan_barcode":
                response = await _scan(api, d)
            case "execute_chore":
                done_by = d.get("done_by") or _done_by(coordinator, d["chore_id"])
                await api.execute_chore(d["chore_id"], done_by, d["skipped"])
            case "reschedule_chore":
                when: datetime | None = d.get("rescheduled_date")
                if when is not None and when.tzinfo is not None:
                    when = dt_util.as_local(when)
                await api.update_object("chores", d["chore_id"], {
                    # Basil's times are the home's wall-clock time; no date clears the reschedule
                    "rescheduled_date": when.strftime("%Y-%m-%d %H:%M:%S") if when else None,
                    "rescheduled_next_execution_assigned_to_user_id": d.get("assigned_to"),
                })
            case "consume_recipe":
                await api.post(f"/recipes/{d['recipe_id']}/consume")
            case "add_missing_products_to_shopping_list":
                await api.post("/stock/shoppinglist/add-missing-products", {"list_id": d["list_id"]})
            case "remove_product_in_shopping_list":
                await api.post("/stock/shoppinglist/remove-product", {
                    "product_id": d["product_id"], "product_amount": d["amount"], "list_id": d["list_id"],
                })
            case "add_object":
                created = await api.add_object(d["entity_type"], d["data"])
                response = {"created_object_id": (created or {}).get("created_object_id")}
            case "update_object":
                await api.update_object(d["entity_type"], d["object_id"], d["data"])
            case "delete_object":
                await api.delete_object(d["entity_type"], d["object_id"])
    except BasilForbidden as err:
        raise HomeAssistantError(f"Basil didn't allow that: {err}") from err
    except BasilError as err:
        if err.status in (400, 404):
            raise ServiceValidationError(f"Basil couldn't do that: {err}") from err
        raise HomeAssistantError(f"Basil couldn't do that: {err}") from err
    await coordinator.async_request_refresh()
    return response if call.return_response else None


async def _scan(api, d: dict) -> dict[str, Any]:
    """A barcode, or a Basil label code like grcy:p:12: look it up, then add, consume or open some."""
    barcode, mode = d["barcode"].strip(), d["mode"]
    try:
        details = await api.product_by_barcode(barcode)
    except BasilError as err:
        if err.status in (400, 404):
            raise ServiceValidationError(f"Basil doesn't know the barcode {barcode}") from err
        raise
    if mode == "add":
        await api.barcode_action(barcode, "add", _clean({
            "amount": d["amount"], "price": d.get("price"), "best_before_date": d.get("best_before_date"),
        }))
    elif mode == "consume":
        await api.barcode_action(barcode, "consume", {"amount": d["amount"], "spoiled": d["spoiled"]})
    elif mode == "open":
        await api.barcode_action(barcode, "open", {"amount": d["amount"]})
    if mode != "lookup":
        details = await api.product_by_barcode(barcode)
    found = _found(details, barcode, mode)
    if mode == "consume":
        found["leftover_finished"] = await _finish_leftover(api, details)
    return found


async def _finish_leftover(api, details: dict) -> bool:
    """The last of a leftover eaten: its product is deleted, as Basil's apps do. True if it went.
    Leftover is the product's own column on Basil Server, a userfield on grocy. Best effort: a failure
    leaves the product for Basil's apps to sweep up."""
    product = details.get("product") or {}
    pid = product.get("id")
    try:
        if not pid or float(details.get("stock_amount") or 0) > 0:
            return False
        flag = product["leftover"] if "leftover" in product else (await api.product_userfields(pid) or {}).get("leftover")
        if str(flag or "").strip().lower() not in ("1", "1.0", "true"):
            return False
        await api.delete_object("products", pid)
        return True
    except (BasilError, ValueError) as err:
        _LOGGER.warning("Couldn't delete the eaten leftover %s: %s", pid, err)
        return False


@callback
def async_register_services(hass: HomeAssistant) -> None:
    async def handler(call: ServiceCall) -> ServiceResponse:
        return await _handle(hass, call)

    for name, schema in SCHEMAS.items():
        responds = (
            SupportsResponse.OPTIONAL if name in ("scan_barcode", "add_object") else SupportsResponse.NONE
        )
        hass.services.async_register(DOMAIN, name, handler, schema=schema, supports_response=responds)
