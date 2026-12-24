"""A fake Basil Server for the integration's tests, shaped like the real server's answers."""

from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import patch

import pytest
from homeassistant.const import CONF_API_KEY, CONF_URL
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.basil.api import BasilError, BasilForbidden
from custom_components.basil.const import DOMAIN

URL = "http://basil.test:9283"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


def day(n: int) -> str:
    return (date.today() + timedelta(days=n)).isoformat()


class FakeApi:
    """Stands in for BasilApi. Records changes in .calls."""

    def __init__(self, *args, **kwargs) -> None:
        self.url = URL
        self.modules_ = {"stock": "view", "shopping_list": "edit", "recipes": "view", "meal_plan": "view",
                         "chores": "edit", "calendar": "none", "dashboards": "none"}
        self.calls: list[tuple] = []
        self.lists = [{"id": 1, "name": "Shopping List"}, {"id": 2, "name": "Hardware"}]
        self.items = [
            {"id": 229, "product_id": 594, "note": None, "amount": 1, "shopping_list_id": 1, "done": 0,
             "product_name": "Tortilla Chips", "qu_name": "Item", "qu_name_plural": "Items",
             "product_group_name": "Snacks"},
            {"id": 230, "product_id": None, "note": "Birthday candles", "amount": 1, "shopping_list_id": 1,
             "done": 0, "product_name": None, "qu_name": None, "qu_name_plural": None, "product_group_name": None},
            {"id": 231, "product_id": 12, "note": "the big one", "amount": 2, "shopping_list_id": 1, "done": 1,
             "product_name": "Milk", "qu_name": "Gallon", "qu_name_plural": "Gallons",
             "product_group_name": "Dairy"},
            {"id": 300, "product_id": None, "note": "Screws", "amount": 1, "shopping_list_id": 2, "done": 0},
        ]
        self.fail: Exception | None = None

    async def system_info(self):
        return {"grocy_version": {"Version": "4.7.1"}, "server": {"name": "basil-server", "version": "0.8.30"}}

    async def check_key(self):
        if self.fail:
            raise self.fail

    async def modules(self):
        if self.fail:
            raise self.fail
        return dict(self.modules_)

    async def shopping_lists(self):
        return list(self.lists)

    async def shopping_items(self):
        return [dict(i) for i in self.items]

    async def volatile(self, days):
        if self.modules_.get("stock") == "none":
            raise BasilForbidden("No access", 403)
        product = {"id": 13, "name": "Bread", "location_id": 5, "qu_id_stock": 2}
        return {
            "due_products": [{"product_id": 13, "amount": 2, "amount_aggregated": 2, "best_before_date": day(1),
                              "product": product}],
            "overdue_products": [],
            "expired_products": [{"product_id": 14, "amount": 1, "best_before_date": day(-3),
                                  "product": {"id": 14, "name": "Yogurt", "location_id": 2, "qu_id_stock": 3}}],
            "missing_products": [{"id": 193, "name": "Parmesan", "amount_missing": 1, "is_partly_in_stock": 1,
                                  "product": {"id": 193, "name": "Parmesan", "location_id": 2, "qu_id_stock": 2}}],
        }

    async def locations(self):
        return [{"id": 2, "name": "Fridge"}, {"id": 5, "name": "Pantry"}]

    async def quantity_units(self):
        return [{"id": 2, "name": "Item", "name_plural": "Items"}, {"id": 3, "name": "Cup", "name_plural": "Cups"}]

    async def meal_plan(self, first, last):
        return [
            {"id": 1, "day": day(0), "type": "recipe", "recipe_id": 7, "note": None, "section_id": 3, "done": 0,
             "basil_school": False},
            {"id": 2, "day": day(0), "type": "note", "note": "Pizza day", "section_id": 2, "done": 0,
             "basil_school": True, "basil_school_kids": [{"id": 5, "name": "Ada", "on": True},
                                                          {"id": 6, "name": "Ben", "on": False}]},
            {"id": 3, "day": day(1), "type": "product", "product_id": 40, "note": None, "section_id": 1, "done": 0},
        ]

    async def meal_plan_sections(self):
        return [{"id": -1, "name": None, "sort_number": -1, "time_info": None},
                {"id": 1, "name": "Breakfast", "sort_number": 10, "time_info": "07:00"},
                {"id": 2, "name": "Lunch", "sort_number": 20, "time_info": "12:00"},
                {"id": 3, "name": "Dinner", "sort_number": 30, "time_info": "18:00"}]

    async def recipes(self):
        return [{"id": 7, "name": "Lasagna", "type": "normal", "base_servings": 4, "picture_file_name": "lasagna.jpg"},
                {"id": 8, "name": "Apple pie", "type": "normal", "base_servings": 8}]

    async def product(self, pid):
        if pid == 40:
            return {"id": 40, "name": "Granola"}
        raise BasilError("Not found", 404)

    async def chores(self):
        return [
            {"chore_id": 2, "chore_name": "Feed the cat", "next_estimated_execution_time": f"{day(-1)} 07:00:00",
             "last_tracked_time": f"{day(-1)} 07:05:00",
             "track_date_only": 0, "next_execution_assigned_to_user_id": 6, "is_paused": 0,
             "next_execution_assigned_user": {"id": 6, "username": "someone@example.com", "display_name": "Sam"}},
            {"chore_id": 3, "chore_name": "Water plants", "next_estimated_execution_time": f"{day(3)} 00:00:00",
             "last_tracked_time": f"{day(-1)} 00:00:00",
             "track_date_only": 1, "next_execution_assigned_to_user_id": None, "is_paused": 0},
            {"chore_id": 4, "chore_name": "Clean gutters", "next_estimated_execution_time": "2999-12-31 23:59:59",
             "track_date_only": 1, "is_paused": 0, "last_tracked_time": "2025-01-05 10:00:00"},
            {"chore_id": 5, "chore_name": "Pool", "next_estimated_execution_time": f"{day(0)} 09:00:00",
             "track_date_only": 0, "is_paused": 1, "paused_until": day(60)},
        ]

    async def add_shopping_note(self, list_id, note):
        self.calls.append(("add", list_id, note))
        self.items.append({"id": 999, "product_id": None, "note": note, "amount": 1, "shopping_list_id": list_id,
                           "done": 0})

    async def update_shopping_item(self, item_id, changes):
        self.calls.append(("update", item_id, changes))
        for i in self.items:
            if i["id"] == item_id:
                i.update(changes)

    async def delete_shopping_item(self, item_id):
        self.calls.append(("delete", item_id))
        self.items = [i for i in self.items if i["id"] != item_id]

    async def execute_chore(self, chore_id, done_by=None, skipped=False):
        self.calls.append(("execute", chore_id, done_by) + (("skipped",) if skipped else ()))

    async def chores_done_since(self, since):
        # the cat's last time in the log; Water plants was only skipped, which the log query leaves out
        return [{"chore_id": 2, "tracked_time": f"{day(-2)} 07:05:00", "skipped": 0, "undone": 0},
                {"chore_id": 2, "tracked_time": f"{day(-4)} 07:00:00", "skipped": 0, "undone": 0}]

    async def chore_definitions(self):
        return [{"id": 2, "name": "Feed the cat", "description": "Half a scoop"}, {"id": 3, "name": "Water plants"}]

    async def stock_current(self):
        return [
            {"product_id": 13, "amount": 2, "amount_aggregated": 2, "amount_opened": 0, "best_before_date": day(1),
             "product": {"id": 13, "name": "Bread", "location_id": 5, "qu_id_stock": 2, "product_group_id": 4,
                         "picture_file_name": "bread.jpg"}},
            {"product_id": 20, "amount": 0, "amount_aggregated": 3, "amount_opened": 1,
             "best_before_date": "2999-12-31", "product": {"id": 20, "name": "Salt", "location_id": 5,
                                                          "qu_id_stock": 3}},
        ]

    async def recipes_fulfillment(self):
        return [{"recipe_id": 7, "need_fulfilled": 1, "missing_products_count": 0},
                {"recipe_id": 8, "need_fulfilled": 0, "missing_products_count": 2}]

    async def product_by_barcode(self, barcode):
        self.calls.append(("lookup", barcode))
        if barcode == "grcy:p:50":
            return await self.product_details(50)
        if barcode != "4011":
            raise BasilError("No product with barcode", 400)
        return await self.product_details(13)

    async def product_details(self, pid):
        # 50: a leftover all eaten, flagged by Basil Server's column; 51: the same on grocy, by its userfield
        products = {13: {"id": 13, "name": "Bread", "leftover": 0}, 50: {"id": 50, "name": "Chili", "leftover": 1},
                    51: {"id": 51, "name": "Soup"}}
        if pid not in products:
            raise BasilError("Not found", 400)
        return {"product": products[pid], "stock_amount": 2 if pid == 13 else 0, "stock_amount_opened": 0,
                "quantity_unit_stock": {"name": "Item", "name_plural": "Items"}, "next_due_date": day(1)}

    async def product_userfields(self, pid):
        return {"leftover": "1"} if pid == 51 else {}

    async def picture(self, group, name_b64, width):
        self.calls.append(("picture", group, name_b64, width))
        return b"JPEG", "image/jpeg"

    async def post(self, path, body=None):
        self.calls.append(("post", path, body))

    async def add_object(self, entity, data):
        self.calls.append(("add_object", entity, data))
        return {"created_object_id": 77}

    async def update_object(self, entity, object_id, data):
        self.calls.append(("update_object", entity, object_id, data))

    async def delete_object(self, entity, object_id):
        self.calls.append(("delete_object", entity, object_id))

    async def stock_action(self, product_id, action, body):
        self.calls.append(("stock", product_id, action, body))

    async def barcode_action(self, barcode, action, body):
        self.calls.append(("barcode", barcode, action, body))


@pytest.fixture
def fake_api():
    api = FakeApi()
    with (
        patch("custom_components.basil.BasilApi", return_value=api),
        patch("custom_components.basil.config_flow.BasilApi", return_value=api),
    ):
        yield api


@pytest.fixture
def entry():
    return MockConfigEntry(domain=DOMAIN, title="Basil", data={CONF_URL: URL, CONF_API_KEY: "secret"})
