"""Turns Basil Server's answers into the plain lists the entities and cards show.

No Home Assistant imports, so it's tested on its own. Times from the server are local wall-clock times
with no zone ("2026-12-25 07:00:00"); they are compared with Home Assistant's local time, as both run
in the same home.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Any

# Makes a picture's dashboard address from its picture group and file name, or None
Picture = Callable[[str, str | None], str | None]

# grocy's "never" for a chore with no schedule
NEVER = "2999"
CHORE_SOON_DAYS = 5


def _num(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def amount_text(amount: Any) -> str:
    n = _num(amount)
    return str(int(n)) if n == int(n) else f"{n:g}"


def unit_name(unit: dict | None, amount: Any) -> str:
    if not unit:
        return ""
    plural = unit.get("name_plural") or unit.get("name") or ""
    return (unit.get("name") or "") if _num(amount) == 1 else plural


def parse_day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def parse_time(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace(" ", "T"))
    except ValueError:
        return None


# ---------------------------------------------------------------- shopping lists


def shopping_lists(lists: list[dict], items: list[dict]) -> list[dict]:
    """Each list with its items, product group by product group as Basil Web shows them."""
    out = []
    for lst in sorted(lists, key=lambda x: int(x.get("id") or 0)):
        rows = []
        for it in items:
            if int(it.get("shopping_list_id") or 1) != int(lst["id"]):
                continue
            product = it.get("product_name")
            note = (it.get("note") or "").strip()
            amount = it.get("amount")
            unit = (it.get("qu_name") if _num(amount) == 1 else it.get("qu_name_plural")) or it.get("qu_name") or ""
            rows.append(
                {
                    "id": int(it["id"]),
                    "name": product or note or "Item",
                    "note": note if product else "",
                    "amount": _num(amount),
                    "amount_text": f"{amount_text(amount)} {unit}".strip() if product else "",
                    "group": it.get("product_group_name") or "",
                    "product_id": it.get("product_id"),
                    "done": str(it.get("done")) in ("1", "True", "true"),
                }
            )
        rows.sort(key=lambda r: (r["done"], r["group"] == "", r["group"].lower(), r["name"].lower()))
        out.append({"id": int(lst["id"]), "name": lst.get("name") or "Shopping list", "items": rows})
    return out


def shopping_description(item: dict) -> str | None:
    return " · ".join(x for x in (item["amount_text"], item["note"]) if x) or None


# ---------------------------------------------------------------- stock


STOCK_KINDS = (
    # (key in our data, key in /stock/volatile)
    ("expired", "expired_products"),
    ("overdue", "overdue_products"),
    ("due_soon", "due_products"),
    ("low", "missing_products"),
)


def stock(volatile: dict, locations: list[dict], units: list[dict]) -> dict[str, list[dict]]:
    loc_names = {int(x["id"]): x.get("name") or "" for x in locations}
    unit_by_id = {int(x["id"]): x for x in units}
    out: dict[str, list[dict]] = {}
    for key, source in STOCK_KINDS:
        rows = []
        for p in volatile.get(source) or []:
            product = p.get("product") or {}
            pid = int(p.get("product_id") or p.get("id") or product.get("id") or 0)
            unit = unit_by_id.get(int(product.get("qu_id_stock") or 0))
            if key == "low":
                amount = p.get("amount_missing")
                text = f"{amount_text(amount)} {unit_name(unit, amount)} short".replace("  ", " ")
                due = None
            else:
                amount = p.get("amount_aggregated", p.get("amount"))
                text = f"{amount_text(amount)} {unit_name(unit, amount)}".strip()
                due = p.get("best_before_date")
            rows.append(
                {
                    "id": pid,
                    "name": p.get("name") or product.get("name") or f"Product {pid}",
                    "amount": _num(amount),
                    "amount_text": text,
                    "due": due,
                    "location": loc_names.get(int(product.get("location_id") or 0), ""),
                }
            )
        rows.sort(key=lambda r: (r["due"] or "9999", r["name"].lower()))
        out[key] = rows
    return out


def _never(day: Any) -> bool:
    return str(day or "").startswith("2999")


def stock_current(rows: list[dict], locations: list[dict], units: list[dict], picture: Picture) -> list[dict]:
    """Everything in stock, by name, with its next due date (None when it never goes off)."""
    loc_names = {int(x["id"]): x.get("name") or "" for x in locations}
    unit_by_id = {int(x["id"]): x for x in units}
    out = []
    for r in rows:
        product = r.get("product") or {}
        pid = int(r.get("product_id") or product.get("id") or 0)
        amount = r.get("amount_aggregated", r.get("amount"))
        unit = unit_by_id.get(int(product.get("qu_id_stock") or 0))
        due = r.get("best_before_date")
        out.append(
            {
                "id": pid,
                "name": product.get("name") or f"Product {pid}",
                "amount": _num(amount),
                "amount_text": f"{amount_text(amount)} {unit_name(unit, amount)}".strip(),
                # a parent product's amount counts its sub-products; this is its own
                "own_amount": _num(r.get("amount")),
                "opened": _num(r.get("amount_opened_aggregated", r.get("amount_opened"))),
                "unit": (unit or {}).get("name") or "",
                "unit_id": int(product["qu_id_stock"]) if product.get("qu_id_stock") else None,
                "group_id": int(product["product_group_id"]) if product.get("product_group_id") else None,
                "due": None if _never(due) else due,
                "location": loc_names.get(int(product.get("location_id") or 0), ""),
                "picture_url": picture("productpictures", product.get("picture_file_name")),
            }
        )
    out.sort(key=lambda r: r["name"].lower())
    return out


# ---------------------------------------------------------------- recipes


def recipes(rows: list[dict], fulfillment: list[dict], picture: Picture) -> list[dict]:
    """The household's recipes (not the meal plan's copies), by name, with whether stock covers them."""
    ful = {int(f.get("recipe_id") or 0): f for f in fulfillment}
    out = []
    for r in rows:
        if r.get("type") not in (None, "normal"):
            continue
        f = ful.get(int(r["id"])) or {}
        out.append(
            {
                "id": int(r["id"]),
                "name": r.get("name") or f"Recipe {r['id']}",
                "servings": _num(r.get("base_servings")) or None,
                "in_stock": str(f.get("need_fulfilled")) in ("1", "True", "true"),
                "missing": int(_num(f.get("missing_products_count"))),
                "picture_url": picture("recipepictures", r.get("picture_file_name")),
            }
        )
    out.sort(key=lambda r: r["name"].lower())
    return out


# ---------------------------------------------------------------- meal plan


def meal_days(
    entries: list[dict],
    sections: list[dict],
    recipes: dict[int, str],
    products: dict[int, str],
    first: date,
    days: int,
) -> list[dict]:
    """Each day from first, with its meals in section order, as Basil Web's plan lists them."""
    sec = {int(s["id"]): s for s in sections}
    by_day: dict[str, list[dict]] = {}
    for e in entries:
        day = str(e.get("day") or "")[:10]
        s = sec.get(int(e.get("section_id") or -1)) or {}
        kind = e.get("type") or "note"
        note = (e.get("note") or "").strip()
        if kind == "recipe":
            title = recipes.get(int(e.get("recipe_id") or 0)) or note or "Recipe"
        elif kind == "product":
            title = products.get(int(e.get("product_id") or 0)) or note or "Product"
        else:
            title = note or "Note"
        kids = e.get("basil_school_kids") or []
        by_day.setdefault(day, []).append(
            {
                "id": int(e["id"]),
                "type": kind,
                "recipe_id": int(e["recipe_id"]) if kind == "recipe" and e.get("recipe_id") else None,
                "product_id": int(e["product_id"]) if kind == "product" and e.get("product_id") else None,
                "title": title,
                "note": note if kind != "note" and note != title else "",
                "section": s.get("name") or "",
                "section_id": int(e["section_id"]) if e.get("section_id") is not None else None,
                "time": s.get("time_info") or "",
                "sort": int(s.get("sort_number") or 0),
                "done": str(e.get("done")) in ("1", "True", "true"),
                "school": bool(e.get("basil_school")),
                "kids": [k.get("name") for k in kids if k.get("on")],
            }
        )
    out = []
    for i in range(days):
        d = first + timedelta(days=i)
        meals = sorted(by_day.get(d.isoformat(), []), key=lambda m: (m["sort"], m["id"]))
        for m in meals:
            m.pop("sort", None)
        out.append({"date": d.isoformat(), "meals": meals})
    return out


# ---------------------------------------------------------------- chores


def chore_state(c: dict, now: datetime) -> str:
    """overdue, today, soon, later or none, as Basil Web's Chores colours them."""
    if str(c.get("is_paused")) in ("1", "True", "true"):
        return "paused"
    due = parse_time(c.get("next_estimated_execution_time"))
    if not due or str(c.get("next_estimated_execution_time")).startswith(NEVER):
        return "none"
    date_only = str(c.get("track_date_only")) in ("1", "True", "true")
    if due.date() < now.date() or (not date_only and due < now):
        return "overdue"
    if due.date() == now.date():
        return "today"
    if due.date() <= now.date() + timedelta(days=CHORE_SOON_DAYS):
        return "soon"
    return "later"


def chores(
    rows: list[dict],
    now: datetime,
    definitions: list[dict] | None = None,
    done: list[dict] | None = None,
    done_since: str | None = None,
) -> list[dict]:
    """done: the chore log's rows since done_since that weren't skipped or undone. /chores' last_tracked_time
    counts a skip, so when each chore was last done comes from them; /chores' is kept only when it's older
    than done_since, so it can't be a skip the log left out."""
    about = {int(d["id"]): d for d in definitions or [] if d.get("id") is not None}
    last_done: dict[int, str] = {}
    for entry in done or []:
        cid, when = int(entry.get("chore_id") or 0), str(entry.get("tracked_time") or "")
        if when > last_done.get(cid, ""):
            last_done[cid] = when
    out = []
    for c in rows:
        cid = int(c.get("chore_id") or c.get("id"))
        last = last_done.get(cid)
        if not last and (done_since is None or str(c.get("last_tracked_time") or "") < done_since):
            last = c.get("last_tracked_time")
        when = c.get("next_estimated_execution_time")
        scheduled = bool(when) and not str(when).startswith(NEVER)
        user = c.get("next_execution_assigned_user") or {}
        out.append(
            {
                "id": cid,
                "name": c.get("chore_name") or f"Chore {c.get('chore_id')}",
                "due": str(when).replace(" ", "T") if scheduled else None,
                "date_only": str(c.get("track_date_only")) in ("1", "True", "true"),
                "assigned_id": c.get("next_execution_assigned_to_user_id"),
                # display name only: the account's username is often an email address
                "assigned": user.get("display_name") or " ".join(
                    x for x in (user.get("first_name"), user.get("last_name")) if x
                ),
                "paused_until": c.get("paused_until") if str(c.get("is_paused")) in ("1", "True", "true") else None,
                "state": chore_state(c, now),
                "description": (about.get(cid) or {}).get("description") or "",
                "last_done": str(last).replace(" ", "T") if last else None,
            }
        )
    order = {"overdue": 0, "today": 1, "soon": 2, "later": 3, "none": 4, "paused": 5}
    out.sort(key=lambda c: (order[c["state"]], c["due"] or "9999", c["name"].lower()))
    return out


def chores_due(items: list[dict]) -> list[dict]:
    return [c for c in items if c["state"] in ("overdue", "today")]
