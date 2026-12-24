"""What came with matching grocy's own integration: services, binary sensors, more lists, a calendar, pictures."""

from __future__ import annotations

from datetime import timedelta

import pytest
from homeassistant.const import CONF_API_KEY, CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.util import dt as dt_util

from custom_components.basil.api import BasilForbidden
from custom_components.basil.const import DOMAIN

from pytest_homeassistant_custom_component.common import MockConfigEntry

from .conftest import URL, day
from .test_init import setup


async def test_more_entities(hass: HomeAssistant, fake_api, entry) -> None:
    await setup(hass, entry)
    assert hass.states.get("binary_sensor.basil_something_expired").state == "on"
    assert hass.states.get("binary_sensor.basil_something_overdue").state == "off"
    assert hass.states.get("binary_sensor.basil_something_low").attributes["names"] == ["Parmesan"]
    assert hass.states.get("binary_sensor.basil_chores_overdue").attributes["count"] == 1

    stock = hass.states.get("sensor.basil_in_stock")
    assert stock.state == "2"
    bread, salt = stock.attributes["items"]
    assert bread["name"] == "Bread" and bread["picture_url"].startswith("/api/basil/pictures/")
    assert salt["due"] is None and salt["opened"] == 1 and salt["picture_url"] is None
    assert (bread["group_id"], bread["unit"], bread["unit_id"]) == (4, "Item", 2) and salt["group_id"] is None

    # what automations moved over from grocy's integration read
    chores = {c["name"]: c for c in hass.states.get("sensor.basil_chores").attributes["items"]}
    assert chores["Feed the cat"]["description"] == "Half a scoop"
    assert chores["Feed the cat"]["last_done"] == f"{day(-2)}T07:05:00"
    # a skip (Water plants, yesterday) isn't done; a time older than the log read is kept (Clean gutters)
    assert chores["Water plants"]["description"] == "" and chores["Water plants"]["last_done"] is None
    assert chores["Clean gutters"]["last_done"] == "2025-01-05T10:00:00"
    assert (bread["own_amount"], salt["amount"], salt["own_amount"]) == (2, 3, 0)
    meals = hass.states.get("sensor.basil_meals_planned").attributes["items"]
    assert [(m["date"], m["section_id"], m["title"]) for m in meals][0] == (day(0), 2, "Pizza day")

    recipes = hass.states.get("sensor.basil_recipes").attributes["items"]
    assert [(r["name"], r["in_stock"], r["missing"]) for r in recipes] == [("Apple pie", False, 2), ("Lasagna", True, 0)]
    assert hass.states.get("sensor.basil_meals_planned").state == "3"
    assert hass.states.get("sensor.basil_chores").state == "4"
    assert hass.states.get("todo.basil_stock").state == "2"
    assert hass.states.get("todo.basil_meal_plan").state == "3"


async def test_picture_proxy(hass: HomeAssistant, fake_api, entry, hass_client_no_auth) -> None:
    await setup(hass, entry)
    url = hass.states.get("sensor.basil_in_stock").attributes["items"][0]["picture_url"]
    client = await hass_client_no_auth()
    res = await client.get(url + "&width=200")
    assert res.status == 200 and await res.read() == b"JPEG"
    # grocy's file names go to the server as standard base64
    assert fake_api.calls[-1] == ("picture", "productpictures", "YnJlYWQuanBn", 200)
    # an address the entities didn't hand out is refused
    assert (await client.get(url.replace("YnJlYWQuanBn", "c2VjcmV0"))).status == 404
    assert (await client.get(url.split("?")[0])).status == 404
    assert (await client.get(url.replace("productpictures", "userfiles"))).status == 404


async def call(hass, service, **data):
    return await hass.services.async_call(DOMAIN, service, data, blocking=True)


async def test_stock_and_shopping_services(hass: HomeAssistant, fake_api, entry) -> None:
    await setup(hass, entry)
    await call(hass, "add_product_to_stock", product_id=13, amount=2, best_before_date=day(5))
    assert fake_api.calls[-1] == ("stock", 13, "add", {"amount": 2.0, "best_before_date": day(5)})
    await call(hass, "consume_product_from_stock", product_id=13, amount=1, spoiled=True)
    assert fake_api.calls[-1] == ("stock", 13, "consume", {"amount": 1.0, "spoiled": True,
                                  "transaction_type": "consume", "allow_subproduct_substitution": False})
    await call(hass, "open_product", product_id=13, amount=1)
    assert fake_api.calls[-1][2] == "open"
    await call(hass, "inventory_product", product_id=13, new_amount=0)
    assert fake_api.calls[-1] == ("stock", 13, "inventory", {"new_amount": 0.0})
    await call(hass, "consume_recipe", recipe_id=7)
    assert fake_api.calls[-1] == ("post", "/recipes/7/consume", None)
    await call(hass, "add_missing_products_to_shopping_list", list_id=2)
    assert fake_api.calls[-1] == ("post", "/stock/shoppinglist/add-missing-products", {"list_id": 2})
    await call(hass, "remove_product_in_shopping_list", product_id=12, amount=1)
    assert fake_api.calls[-1] == ("post", "/stock/shoppinglist/remove-product",
                                  {"product_id": 12, "product_amount": 1.0, "list_id": 1})


async def test_scan_barcode(hass: HomeAssistant, fake_api, entry) -> None:
    await setup(hass, entry)
    found = await hass.services.async_call(DOMAIN, "scan_barcode", {"barcode": "4011", "mode": "consume"},
                                           blocking=True, return_response=True)
    assert ("barcode", "4011", "consume", {"amount": 1.0, "spoiled": False}) in fake_api.calls
    assert found["name"] == "Bread" and found["product_id"] == 13 and found["unit_plural"] == "Items"
    with pytest.raises(ServiceValidationError, match="doesn't know"):
        await call(hass, "scan_barcode", barcode="000", mode="lookup")


async def test_the_last_of_a_leftover_takes_its_product(hass: HomeAssistant, fake_api, entry) -> None:
    await setup(hass, entry)
    # Bread isn't a leftover and has some left: it stays
    found = await hass.services.async_call(DOMAIN, "scan_barcode", {"barcode": "4011", "mode": "consume"},
                                           blocking=True, return_response=True)
    assert found["leftover_finished"] is False
    assert not any(c[0] == "delete_object" for c in fake_api.calls)
    # A leftover's label scanned out, the last of it: its product is deleted
    found = await hass.services.async_call(DOMAIN, "scan_barcode", {"barcode": "grcy:p:50", "mode": "consume"},
                                           blocking=True, return_response=True)
    assert found["leftover_finished"] is True and found["name"] == "Chili"
    assert fake_api.calls[-1] == ("delete_object", "products", 50)
    # Looking one up or opening one never deletes it
    fake_api.calls.clear()
    await call(hass, "scan_barcode", barcode="grcy:p:50", mode="lookup")
    await call(hass, "scan_barcode", barcode="grcy:p:50", mode="open")
    assert not any(c[0] == "delete_object" for c in fake_api.calls)
    # By product id too, on grocy where the flag is a userfield; an inventory correction isn't eating it
    await call(hass, "consume_product_from_stock", product_id=51, amount=1, transaction_type="inventory-correction")
    assert not any(c[0] == "delete_object" for c in fake_api.calls)
    await call(hass, "consume_product_from_stock", product_id=51, amount=1)
    assert fake_api.calls[-1] == ("delete_object", "products", 51)


async def test_chore_services(hass: HomeAssistant, fake_api, entry) -> None:
    await setup(hass, entry)
    await call(hass, "execute_chore", chore_id=2)
    assert fake_api.calls[-1] == ("execute", 2, 6)  # Sam's turn
    await call(hass, "execute_chore", chore_id=2, done_by=9, skipped=True)
    assert fake_api.calls[-1] == ("execute", 2, 9, "skipped")
    when = dt_util.now().replace(microsecond=0) + timedelta(days=1)
    await call(hass, "reschedule_chore", chore_id=3, rescheduled_date=when.isoformat(), assigned_to=6)
    assert fake_api.calls[-1] == ("update_object", "chores", 3, {
        "rescheduled_date": dt_util.as_local(when).strftime("%Y-%m-%d %H:%M:%S"),
        "rescheduled_next_execution_assigned_to_user_id": 6})


async def test_object_services(hass: HomeAssistant, fake_api, entry) -> None:
    await setup(hass, entry)
    made = await hass.services.async_call(
        DOMAIN, "add_object", {"entity_type": "chores", "data": {"name": "Descale"}}, blocking=True, return_response=True
    )
    assert made == {"created_object_id": 77}
    await call(hass, "update_object", entity_type="products", object_id=13, data={"min_stock_amount": 2})
    await call(hass, "delete_object", entity_type="meal_plan", object_id=3)
    assert fake_api.calls[-2:] == [("update_object", "products", 13, {"min_stock_amount": 2}),
                                   ("delete_object", "meal_plan", 3)]
    with pytest.raises(Exception):
        await call(hass, "delete_object", entity_type="api_keys", object_id=1)

    async def refused(*args):
        raise BasilForbidden("Needs Manage on chores", 403)

    fake_api.update_object = refused
    with pytest.raises(HomeAssistantError, match="didn't allow"):
        await call(hass, "reschedule_chore", chore_id=3)


async def todo(hass, service, entity, **data):
    await hass.services.async_call("todo", service, data, target={"entity_id": entity}, blocking=True)


async def test_meal_plan_and_stock_lists(hass: HomeAssistant, fake_api, entry) -> None:
    fake_api.modules_ |= {"meal_plan": "edit", "stock": "edit"}
    await setup(hass, entry)
    await todo(hass, "update_item", "todo.basil_meal_plan", item="Dinner: Lasagna", status="completed")
    assert fake_api.calls[-1] == ("update_object", "meal_plan", 1, {"done": 1})
    with pytest.raises(ServiceValidationError, match="school meal"):
        await todo(hass, "update_item", "todo.basil_meal_plan", item="Lunch: Pizza day", status="completed")
    await todo(hass, "remove_item", "todo.basil_meal_plan", item=["Breakfast: Granola"])
    assert fake_api.calls[-1] == ("delete_object", "meal_plan", 3)
    await todo(hass, "update_item", "todo.basil_stock", item="Bread", status="completed")
    assert fake_api.calls[-1] == ("stock", 13, "consume", {"amount": 2.0})


async def test_making_chores_needs_manage(hass: HomeAssistant, fake_api, entry) -> None:
    await setup(hass, entry)
    with pytest.raises(Exception):
        await todo(hass, "add_item", "todo.basil_chores", item="Descale the kettle")
    fake_api.modules_["chores"] = "manage"
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await todo(hass, "add_item", "todo.basil_chores", item="Descale the kettle")
    assert fake_api.calls[-1] == ("add_object", "chores", {"name": "Descale the kettle", "period_type": "manually"})


async def test_chores_done_by_the_account(hass: HomeAssistant, fake_api) -> None:
    entry = MockConfigEntry(domain=DOMAIN, title="Basil", data={CONF_URL: URL, CONF_API_KEY: "secret"},
                            options={"chore_done_by": "account"})
    await setup(hass, entry)
    await todo(hass, "update_item", "todo.basil_chores", item="Feed the cat", status="completed")
    assert fake_api.calls[-1] == ("execute", 2, None)


async def test_calendar(hass: HomeAssistant, fake_api, entry) -> None:
    await setup(hass, entry)
    cal = hass.states.get("calendar.basil_calendar")
    assert cal is not None
    start = dt_util.start_of_local_day() - timedelta(days=2)
    got = await hass.services.async_call(
        "calendar", "get_events", {"start_date_time": start, "end_date_time": start + timedelta(days=10)},
        target={"entity_id": "calendar.basil_calendar"}, blocking=True, return_response=True,
    )
    summaries = sorted(e["summary"] for e in got["calendar.basil_calendar"]["events"])
    # meals, the chores with a time (not the never or the paused one), and stock with a due date
    assert summaries == ["Bread due", "Breakfast: Granola", "Dinner: Lasagna", "Feed the cat", "Lunch: Pizza day",
                         "Water plants"]
