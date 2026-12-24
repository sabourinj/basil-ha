"""To-do lists: one per Basil shopping list, and the chores.

Ticking a shopping list item marks it done in Basil, as ticking it in the apps does. Completing a
chore tracks it as done (by whoever's turn it was) and it comes back at its next due time.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from homeassistant.components.todo import TodoItem, TodoItemStatus, TodoListEntity, TodoListEntityFeature
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import shape
from .api import BasilError, BasilForbidden
from .const import MODULE_CHORES, MODULE_SHOPPING
from .coordinator import BasilConfigEntry, BasilCoordinator
from .entity import BasilEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: BasilConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    if coordinator.data.can_view(MODULE_CHORES):
        async_add_entities([BasilChoresTodo(coordinator)])
    if not coordinator.data.can_view(MODULE_SHOPPING):
        return

    known: set[int] = set()

    @callback
    def add_new_lists() -> None:
        new = [lst["id"] for lst in coordinator.data.shopping_lists if lst["id"] not in known]
        if new:
            known.update(new)
            async_add_entities(BasilShoppingTodo(coordinator, list_id) for list_id in new)

    add_new_lists()
    entry.async_on_unload(coordinator.async_add_listener(add_new_lists))


async def _run(coordinator: BasilCoordinator, call) -> None:
    try:
        await call
    except BasilForbidden as err:
        raise HomeAssistantError(f"Basil didn't allow that: {err}") from err
    except BasilError as err:
        raise HomeAssistantError(f"Basil couldn't do that: {err}") from err
    await coordinator.async_request_refresh()


class BasilShoppingTodo(BasilEntity, TodoListEntity):
    _attr_translation_key = "shopping_list"
    module = MODULE_SHOPPING

    def __init__(self, coordinator: BasilCoordinator, list_id: int) -> None:
        super().__init__(coordinator, f"shopping_list_{list_id}")
        self.list_id = list_id

    @property
    def _list(self) -> dict | None:
        return next((x for x in self.coordinator.data.shopping_lists if x["id"] == self.list_id), None)

    @property
    def available(self) -> bool:
        return super().available and self._list is not None

    @property
    def name(self) -> str:
        lst = self._list
        return lst["name"] if lst else "Shopping list"

    @property
    def supported_features(self) -> TodoListEntityFeature:
        if not self.coordinator.data.can_edit(MODULE_SHOPPING):
            return TodoListEntityFeature(0)
        return (
            TodoListEntityFeature.CREATE_TODO_ITEM
            | TodoListEntityFeature.UPDATE_TODO_ITEM
            | TodoListEntityFeature.DELETE_TODO_ITEM
            | TodoListEntityFeature.SET_DESCRIPTION_ON_ITEM
        )

    @property
    def todo_items(self) -> list[TodoItem]:
        lst = self._list
        if not lst:
            return []
        return [
            TodoItem(
                uid=str(it["id"]),
                summary=it["name"],
                description=shape.shopping_description(it),
                status=TodoItemStatus.COMPLETED if it["done"] else TodoItemStatus.NEEDS_ACTION,
            )
            for it in lst["items"]
        ]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        lst = self._list
        return {"list_id": self.list_id, "items": lst["items"] if lst else []}

    def _item(self, uid: str | None) -> dict:
        lst = self._list
        for it in lst["items"] if lst else []:
            if str(it["id"]) == str(uid):
                return it
        raise ServiceValidationError(f"No item {uid} on this list")

    async def async_create_todo_item(self, item: TodoItem) -> None:
        note = (item.summary or "").strip()
        if item.description:
            note = f"{note} ({item.description.strip()})" if note else item.description.strip()
        await _run(self.coordinator, self.coordinator.api.add_shopping_note(self.list_id, note))

    async def async_update_todo_item(self, item: TodoItem) -> None:
        current = self._item(item.uid)
        changes: dict[str, Any] = {}
        if item.status is not None:
            done = item.status == TodoItemStatus.COMPLETED
            if done != current["done"]:
                changes["done"] = 1 if done else 0
        if current["product_id"]:
            # a product's name is the product's: only its note can change here
            if item.summary and item.summary != current["name"]:
                raise ServiceValidationError("Rename the product in Basil; only its note can change here")
            note = (item.description or "").removeprefix(current["amount_text"]).lstrip(" ·")
            if item.description is not None and note != current["note"]:
                changes["note"] = note or None
        elif item.summary and item.summary != current["name"]:
            changes["note"] = item.summary
        if changes:
            await _run(self.coordinator, self.coordinator.api.update_shopping_item(current["id"], changes))

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        for uid in uids:
            try:
                await self.coordinator.api.delete_shopping_item(int(uid))
            except BasilError as err:
                raise HomeAssistantError(f"Basil couldn't remove that item: {err}") from err
        await self.coordinator.async_request_refresh()


class BasilChoresTodo(BasilEntity, TodoListEntity):
    _attr_translation_key = "chores"
    module = MODULE_CHORES

    def __init__(self, coordinator: BasilCoordinator) -> None:
        super().__init__(coordinator, "chores")

    @property
    def supported_features(self) -> TodoListEntityFeature:
        if not self.coordinator.data.can_edit(MODULE_CHORES):
            return TodoListEntityFeature(0)
        return TodoListEntityFeature.UPDATE_TODO_ITEM

    @property
    def todo_items(self) -> list[TodoItem]:
        out = []
        for c in self.coordinator.data.chores:
            due: date | datetime | None = None
            if c["due"]:
                when = shape.parse_time(c["due"])
                if when:
                    due = when.date() if c["date_only"] else when.replace(tzinfo=dt_util.get_default_time_zone())
            bits = []
            if c["assigned"]:
                bits.append(f"{c['assigned']}’s turn")
            if c["paused_until"]:
                bits.append(f"Paused until {c['paused_until'][:10]}")
            out.append(
                TodoItem(
                    uid=str(c["id"]),
                    summary=c["name"],
                    due=due,
                    description=" · ".join(bits) or None,
                    status=TodoItemStatus.NEEDS_ACTION,
                )
            )
        return out

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"items": self.coordinator.data.chores}

    async def async_update_todo_item(self, item: TodoItem) -> None:
        if item.status != TodoItemStatus.COMPLETED:
            return  # chores only get done here: their name and schedule are set in Basil
        chore = next((c for c in self.coordinator.data.chores if str(c["id"]) == str(item.uid)), None)
        if chore is None:
            raise ServiceValidationError(f"No chore {item.uid}")
        # done by whoever's turn it was, as the wall tablet can't tell who tapped it
        await _run(self.coordinator, self.coordinator.api.execute_chore(chore["id"], chore["assigned_id"]))
