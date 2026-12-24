"""Set-up, entities, and the changes the dashboard makes."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.basil.api import BasilAuthError
from custom_components.basil.const import CARDS_URL


async def setup(hass: HomeAssistant, entry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_entities(hass: HomeAssistant, fake_api, entry) -> None:
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED

    shop = hass.states.get("todo.basil_shopping_list")
    assert shop.state == "2"  # two to buy, one done
    assert shop.attributes["list_id"] == 1
    names = [i["name"] for i in shop.attributes["items"]]
    assert names == ["Birthday candles", "Tortilla Chips", "Milk"] or names == ["Tortilla Chips", "Birthday candles", "Milk"]
    milk = shop.attributes["items"][-1]
    assert milk["done"] and milk["amount_text"] == "2 Gallons" and milk["note"] == "the big one"
    assert hass.states.get("todo.basil_hardware").state == "1"

    assert hass.states.get("sensor.basil_expired").state == "1"
    assert hass.states.get("sensor.basil_overdue").state == "0"
    due = hass.states.get("sensor.basil_due_soon")
    assert due.state == "1"
    assert due.attributes["items"][0] | {} == {
        "id": 13, "name": "Bread", "amount": 2.0, "amount_text": "2 Items", "due": due.attributes["items"][0]["due"],
        "location": "Pantry",
    }
    low = hass.states.get("sensor.basil_low_stock")
    assert low.attributes["items"][0]["amount_text"] == "1 Item short"

    meals = hass.states.get("sensor.basil_meals_today")
    assert meals.state == "2"
    today = meals.attributes["items"]
    assert [m["section"] for m in today] == ["Lunch", "Dinner"]
    assert today[0]["school"] and today[0]["kids"] == ["Ada"]
    assert today[1]["title"] == "Lasagna"
    assert meals.attributes["days"][1]["meals"][0]["title"] == "Granola"

    chores_due = hass.states.get("sensor.basil_chores_due")
    assert chores_due.state == "1"  # the cat; the paused pool isn't due
    chores = hass.states.get("todo.basil_chores")
    states = {c["name"]: c["state"] for c in chores.attributes["items"]}
    assert states == {"Feed the cat": "overdue", "Water plants": "soon", "Clean gutters": "none", "Pool": "paused"}
    # no email addresses in what the dashboard can see
    assert "example.com" not in str(chores.attributes)

    # the cards are loaded on every dashboard
    assert any(CARDS_URL in url for url in hass.data["frontend_extra_module_url"].urls)


async def test_cards_and_fonts_are_served(hass: HomeAssistant, fake_api, entry, hass_client) -> None:
    await setup(hass, entry)
    client = await hass_client()
    res = await client.get(CARDS_URL)
    assert res.status == 200 and "basil-shopping-list-card" in await res.text()
    res = await client.get(CARDS_URL.replace("basil-cards.js", "fonts/PlusJakartaSans.ttf"))
    assert res.status == 200 and len(await res.read()) > 100_000


async def test_tick_add_and_remove(hass: HomeAssistant, fake_api, entry) -> None:
    await setup(hass, entry)
    await hass.services.async_call(
        "todo", "update_item", {"entity_id": "todo.basil_shopping_list", "item": "229", "status": "completed"},
        blocking=True,
    )
    assert fake_api.calls[-1] == ("update", 229, {"done": 1})
    await hass.services.async_call(
        "todo", "update_item", {"entity_id": "todo.basil_shopping_list", "item": "231", "status": "needs_action"},
        blocking=True,
    )
    assert fake_api.calls[-1] == ("update", 231, {"done": 0})

    await hass.services.async_call(
        "todo", "add_item", {"entity_id": "todo.basil_hardware", "item": "Nails"}, blocking=True
    )
    assert fake_api.calls[-1] == ("add", 2, "Nails")

    await hass.services.async_call(
        "todo", "remove_completed_items", {"entity_id": "todo.basil_shopping_list"}, blocking=True
    )
    assert ("delete", 229) in fake_api.calls and ("delete", 231) in fake_api.calls
    await hass.async_block_till_done()
    assert hass.states.get("todo.basil_shopping_list").state == "1"


async def test_rename_note_only(hass: HomeAssistant, fake_api, entry) -> None:
    await setup(hass, entry)
    await hass.services.async_call(
        "todo", "update_item", {"entity_id": "todo.basil_shopping_list", "item": "230", "rename": "Candles"},
        blocking=True,
    )
    assert fake_api.calls[-1] == ("update", 230, {"note": "Candles"})


async def test_chore_done(hass: HomeAssistant, fake_api, entry) -> None:
    await setup(hass, entry)
    await hass.services.async_call(
        "todo", "update_item", {"entity_id": "todo.basil_chores", "item": "2", "status": "completed"}, blocking=True
    )
    assert fake_api.calls[-1] == ("execute", 2, 6)


async def test_view_only_and_hidden_modules(hass: HomeAssistant, fake_api, entry) -> None:
    fake_api.modules_.update(shopping_list="view", chores="none", stock="none")
    await setup(hass, entry)
    assert hass.states.get("todo.basil_shopping_list").attributes["supported_features"] == 0
    assert hass.states.get("todo.basil_chores") is None
    assert hass.states.get("sensor.basil_chores_due") is None
    assert hass.states.get("sensor.basil_expired") is None
    assert hass.states.get("sensor.basil_meals_today") is not None


async def test_access_taken_away_later(hass: HomeAssistant, fake_api, entry) -> None:
    await setup(hass, entry)
    fake_api.modules_["stock"] = "none"
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.basil_expired").state == "unavailable"
    assert hass.states.get("sensor.basil_meals_today").state == "2"


async def test_new_list_appears(hass: HomeAssistant, fake_api, entry) -> None:
    await setup(hass, entry)
    fake_api.lists.append({"id": 3, "name": "Costco"})
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("todo.basil_costco") is not None
    registry = er.async_get(hass)
    assert registry.async_get("todo.basil_costco").translation_key == "shopping_list"


async def test_bad_key_starts_reauth(hass: HomeAssistant, fake_api, entry) -> None:
    fake_api.fail = BasilAuthError("Unauthorized", 401)
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert any(f["context"]["source"] == "reauth" for f in flows)


async def test_unload(hass: HomeAssistant, fake_api, entry) -> None:
    await setup(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
