"""How Basil Server's answers become the lists the cards show."""

from datetime import date, datetime

from custom_components.basil import shape

NOW = datetime(2026, 12, 24, 10, 0)


def chore(when, date_only=0, paused=0):
    return {"chore_id": 1, "chore_name": "C", "next_estimated_execution_time": when, "track_date_only": date_only,
            "is_paused": paused}


def test_chore_states():
    assert shape.chore_state(chore("2026-12-24 09:00:00"), NOW) == "overdue"  # earlier today, with a time
    assert shape.chore_state(chore("2026-12-24 23:59:59", date_only=1), NOW) == "today"
    assert shape.chore_state(chore("2026-12-24 00:00:00", date_only=1), NOW) == "today"  # date only: due all day
    assert shape.chore_state(chore("2026-12-23 23:59:59", date_only=1), NOW) == "overdue"
    assert shape.chore_state(chore("2026-12-24 18:00:00"), NOW) == "today"
    assert shape.chore_state(chore("2026-12-29 08:00:00"), NOW) == "soon"
    assert shape.chore_state(chore("2027-01-05 08:00:00"), NOW) == "later"
    assert shape.chore_state(chore("2999-12-31 23:59:59"), NOW) == "none"
    assert shape.chore_state(chore(None), NOW) == "none"
    assert shape.chore_state(chore("2026-12-20 08:00:00", paused=1), NOW) == "paused"


def test_chores_order_and_privacy():
    rows = [
        chore("2027-01-05 08:00:00") | {"chore_id": 1, "chore_name": "Later"},
        chore("2026-12-20 08:00:00") | {"chore_id": 2, "chore_name": "Late",
                                        "next_execution_assigned_user": {"username": "a@b.c", "first_name": "Sam"}},
    ]
    out = shape.chores(rows, NOW)
    assert [c["name"] for c in out] == ["Late", "Later"]
    assert out[0]["assigned"] == "Sam" and "a@b.c" not in str(out)
    assert out[0]["due"] == "2026-12-20T08:00:00"
    assert [c["name"] for c in shape.chores_due(out)] == ["Late"]


def test_shopping_list_groups_and_notes():
    items = [
        {"id": 1, "shopping_list_id": 1, "product_name": "Milk", "note": "oat", "amount": 2, "qu_name": "Carton",
         "qu_name_plural": "Cartons", "product_group_name": "Dairy", "product_id": 5, "done": 0},
        {"id": 2, "shopping_list_id": 1, "product_name": None, "note": "Candles", "amount": 1, "done": 0},
        {"id": 3, "shopping_list_id": 1, "product_name": "Apples", "note": None, "amount": 1, "qu_name": "Bag",
         "product_group_name": "Produce", "product_id": 6, "done": 1},
        {"id": 4, "shopping_list_id": 2, "product_name": None, "note": "Nails", "amount": 1, "done": 0},
    ]
    lists = shape.shopping_lists([{"id": 2, "name": "Hardware"}, {"id": 1, "name": "Groceries"}], items)
    assert [x["name"] for x in lists] == ["Groceries", "Hardware"]
    rows = lists[0]["items"]
    assert [r["name"] for r in rows] == ["Milk", "Candles", "Apples"]  # to buy by group, notes after; done last
    assert rows[0]["amount_text"] == "2 Cartons" and rows[0]["note"] == "oat"
    assert rows[1]["amount_text"] == "" and rows[1]["note"] == ""  # a note is its own name
    assert shape.shopping_description(rows[0]) == "2 Cartons · oat"
    assert shape.shopping_description(rows[1]) is None


def test_meal_days_fill_empty_days():
    days = shape.meal_days(
        [{"id": 1, "day": "2026-12-25", "type": "recipe", "recipe_id": 9, "note": "for 8", "section_id": 3}],
        [{"id": 3, "name": "Dinner", "sort_number": 30, "time_info": "18:00"}],
        {9: "Roast"}, {}, date(2026, 12, 24), 3,
    )
    assert [d["date"] for d in days] == ["2026-12-24", "2026-12-25", "2026-12-26"]
    assert days[0]["meals"] == [] and days[2]["meals"] == []
    meal = days[1]["meals"][0]
    assert (meal["title"], meal["note"], meal["section"], meal["time"]) == ("Roast", "for 8", "Dinner", "18:00")


def test_stock_amounts_and_units():
    out = shape.stock(
        {"due_products": [{"product_id": 1, "amount": 0.5, "best_before_date": "2026-12-25",
                           "product": {"name": "Cheese", "qu_id_stock": 1, "location_id": 1}}],
         "missing_products": [{"id": 2, "name": "Eggs", "amount_missing": 12, "product": {"qu_id_stock": 9}}]},
        [{"id": 1, "name": "Fridge"}],
        [{"id": 1, "name": "Pound", "name_plural": "Pounds"}],
    )
    assert out["due_soon"][0]["amount_text"] == "0.5 Pounds"
    assert out["due_soon"][0]["location"] == "Fridge"
    assert out["low"][0]["amount_text"] == "12 short"  # an unknown unit is left out
    assert out["expired"] == [] and out["overdue"] == []
