# Basil for Home Assistant

### *The shopping list, what needs using up, today's meals and the chores due, on your Home Assistant dashboard.*

![The four Basil cards: the shopping list, stock, the meal plan and chores, in the dashboard's own colours](docs/cards.jpg)

![The same cards with basil_colors: true, in Basil's deep plum](docs/cards-basil.jpg)

This is an integration for [Home Assistant](https://www.home-assistant.io/) that reads your
[Basil Server](https://github.com/sabourinj/basil-server), and four dashboard cards that show what it reads.
It suits a wall tablet: the day's list, meals and chores are where people already look, without opening Basil.

Part of [Basil](https://github.com/sabourinj/Basil). Questions and ideas go in the hub's
[Discussions](https://github.com/sabourinj/Basil/discussions), and bugs in its [Issues](https://github.com/sabourinj/Basil/issues).

## What you get

| Card | Shows | You can |
|---|---|---|
| **Basil shopping list** | The list by product group, with amounts and notes, and what's already in the cart | Tick things off, add to the list, clear what's in the cart |
| **Basil stock** | What's expired, overdue, due soon or low, with where it's kept | Look |
| **Basil meal plan** | Today's meals, or the next few days, by section; school meals with who's having them | Look |
| **Basil chores** | Chores due today and overdue (or the next few days, or all of them), and whose turn it is | Tick one off when it's done |

The cards come with the integration and load by themselves: there's no dashboard resource to add. Each finds
its own entity, so a card needs no settings, though each has a few (see below).

They take the dashboard theme's colours, or Basil's own with `basil_colors: true`: Basil's cream with plum ink,
or its deep plum when Home Assistant is in dark mode, with Basil's sage green and its type (Plus Jakarta Sans,
and JetBrains Mono for labels). In a sections view they start full width. They stack their rows when
narrowed to a column, scroll inside a card given a fixed height, and keep what you're typing in the add box
when the list changes underneath it.

The integration makes these entities, which work with Home Assistant's own cards and automations too:

| Entity | State | |
|---|---|---|
| `todo.basil_shopping_list` (one per shopping list) | Items to buy | Tick, add, rename notes, remove |
| `todo.basil_chores` | Chores | Completing one marks it done in Basil; it comes back when it's next due. With Manage on chores, adding one makes a chore done when someone does it |
| `todo.basil_meal_plan` | Meals in the next week not done | Tick one done (school meals excepted), or take it off the plan |
| `todo.basil_stock` | Products in stock | Ticking one uses up all of it |
| `calendar.basil_calendar` | What's on now or next | Planned meals, when each chore is next due, and when stock is due |
| `sensor.basil_expired`, `sensor.basil_overdue`, `sensor.basil_due_soon`, `sensor.basil_low_stock` | How many products | The products in an `items` attribute |
| `sensor.basil_in_stock` | Products in stock | Each with its amount, opened amount, next due date, location and `picture_url` |
| `sensor.basil_recipes` | Recipes | Each with its servings, whether stock covers it, how many products it's missing, and `picture_url` |
| `sensor.basil_meals_today` | Meals planned today | The next week's meals in a `days` attribute |
| `sensor.basil_meals_planned` | Meals planned this week | The meals in an `items` attribute |
| `sensor.basil_chores_due` | Chores due today or overdue | The chores in an `items` attribute |
| `sensor.basil_chores` | Every chore | The chores in an `items` attribute |
| `binary_sensor.basil_something_expired`, `_overdue`, `_due_soon`, `_low` | On while there's any | Their names and `count` |
| `binary_sensor.basil_chores_overdue` | On while a chore's overdue | |

Each entity is there only when the account can see its module, and only lets you change what the account may
change. For example, an automation can remind you when `binary_sensor.basil_something_expired` turns on, or
read out `sensor.basil_meals_today` in the morning.

A `picture_url` shows a product's or recipe's picture on a dashboard without Basil's key: Home Assistant fetches
it from Basil, and the address only works for pictures the entities handed out.

### Actions

For automations and scripts, under **Basil** in the action picker. Basil refuses what the account may not do,
and the action says so. With more than one Basil set up, say which with `config_entry_id`.

| Action | Does |
|---|---|
| `basil.add_product_to_stock` | Adds an amount of a product, with its price, due date and location if you like |
| `basil.consume_product_from_stock` | Uses up an amount, or marks it spoiled. Using the last of a leftover deletes it, as Basil's apps do |
| `basil.open_product` | Marks an amount opened |
| `basil.inventory_product` | Sets how much there is |
| `basil.scan_barcode` | Looks up a barcode or a Basil label code (`grcy:p:12`), then adds, uses or opens some. Returns the product, its amount and due date. Using the last of a leftover deletes it (`leftover_finished` in the response) |
| `basil.execute_chore` | Marks a chore done, or skipped, by whoever you say |
| `basil.reschedule_chore` | Moves a chore's next time, or whose turn it is, for the next time only (needs Manage on chores) |
| `basil.consume_recipe` | Uses up a recipe's ingredients |
| `basil.add_missing_products_to_shopping_list` | Puts everything below its minimum on a shopping list |
| `basil.remove_product_in_shopping_list` | Takes an amount of a product off a shopping list |
| `basil.add_object`, `basil.update_object`, `basil.delete_object` | Changes any of Basil's objects: products, chores, the meal plan and more. `add_object` returns the new id |

Coming from grocy's own integration: its batteries and tasks aren't here, because Basil turned them into custom
entities and chores. Its calendar came from grocy's iCal feed; Basil's is made from the meal plan, chores and stock.

## Setting it up

### 1. Make an account for Home Assistant on Basil Server

On Basil Server's admin page, open **Accounts** and choose **New service**. Call it something like
*Home Assistant*, then set its access for each module:

* **None** hides a module: its card says there's nothing to show and its entities aren't made.
* **View** shows it.
* **Edit** also lets the dashboard tick off the shopping list and mark chores done.

A wall tablet anyone can tap might want **Edit** on the shopping list and chores, and **View** on Stock and the
Meal plan. Copy the account's API key.

### 2. Install the integration

With Home Assistant's **Marketplace** (Home Assistant 2026.12 and later): open **Settings › Marketplace**, add
`https://github.com/sabourinj/basil-ha` as a custom repository, then install **Basil** and restart Home Assistant.

With [HACS](https://hacs.xyz/), on older versions: open HACS, then the menu (⋮) › **Custom repositories**, and
add `https://github.com/sabourinj/basil-ha` as an **Integration**. Search for **Basil**, download it, and restart
Home Assistant.

By hand: copy `custom_components/basil` into your Home Assistant's `config/custom_components/` folder and
restart.

### 3. Connect it

In Home Assistant, go to **Settings › Devices & services › Add integration**, choose **Basil**, and enter:

* **Server address**: Basil Server's address as Home Assistant reaches it. When Basil Server is the Home
  Assistant add-on, use the internal address its admin page shows, like `http://a5c9d892-basil-server:9283`.
  Otherwise, `http://<host>:9283`, or your HTTPS address.
* **API key**: the key from step 1.
* **Check the server's certificate**: leave on, unless it's an `https` address with a self-signed certificate.

To change these later, choose **Reconfigure** on the Basil entry.

It works with a plain grocy server too, without module access or school meals.

### 4. Add the cards

Edit a dashboard, **Add card**, and search for **Basil**. Or in YAML:

```yaml
type: custom:basil-shopping-list-card
```

```yaml
type: custom:basil-meals-card
days: 3
basil_colors: true
```

## Card options

All are optional. Every card takes these two:

| Option | Default | |
|---|---|---|
| `basil_colors` | `false` | Basil's colours and type in place of the theme's |
| `max_height` | none | The most height before the card scrolls, like `400px` or `400` (handy for a long shopping list) |

**`custom:basil-shopping-list-card`**

| Option | Default | |
|---|---|---|
| `entity` | the first list | Another list's `todo.` entity, when you have more than one |
| `title` | the list's name | |
| `group` | `true` | Group by product group |
| `show_done` | `true` | Show what's in the cart, with a **Clear** button |
| `add` | `true` | Show the box to add to the list |

**`custom:basil-stock-card`**

| Option | Default | |
|---|---|---|
| `show` | all four | Any of `expired`, `overdue`, `due_soon`, `low_stock` |
| `max_items` | `5` | The most products in each section |
| `show_location` | `true` | Show where each product is kept |
| `title` | Stock | |

**`custom:basil-meals-card`**

| Option | Default | |
|---|---|---|
| `days` | `1` | Days to show, from today (up to the integration's *Days of the meal plan to fetch*) |
| `show_done` | `true` | Show meals already eaten |
| `title` | Today's meals, or Meal plan | |

**`custom:basil-chores-card`**

| Option | Default | |
|---|---|---|
| `show` | `due` | `due`: today and overdue. `soon`: the next few days too. `all`: every chore |
| `max_items` | `10` | |
| `show_assigned` | `true` | Show whose turn it is |
| `title` | Chores | |

Marking a chore done from the dashboard records it as done by whoever's turn it was, as Home Assistant can't tell
who tapped it. Chores with no one's turn are recorded as done by the Home Assistant account. The integration's
options can make it the Home Assistant account every time.

## Integration options

**Settings › Devices & services › Basil › Configure**:

* **Days counted as due soon** (5): how far ahead `sensor.basil_due_soon` looks.
* **Days of the meal plan to fetch** (7).
* **Seconds between updates** (60). Ticks and actions update straight away.
* **Chores ticked off here are done by**: whoever's turn it was (the default), or the Home Assistant account.

Basil's leaf is the integration's icon, in `custom_components/basil/brand/` (Home Assistant 2026.3 and later
show it). It appears once Basil is installed: in the Marketplace, Devices & services and Settings › Updates.

## Development

```sh
uv run --python 3.13 --group test pytest
```

To see the cards without Home Assistant, serve this folder (`python3 -m http.server 8767`) and open
`http://localhost:8767/demo/`, or `/demo/?dark`.

## License

MIT. The fonts the cards use for `basil_colors` (Plus Jakarta Sans and JetBrains Mono) are under the SIL Open
Font License: see [custom_components/basil/www/fonts/OFL.txt](custom_components/basil/www/fonts/OFL.txt).
