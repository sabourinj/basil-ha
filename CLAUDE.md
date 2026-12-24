# basil-ha

Basil's Home Assistant integration (`custom_components/basil`) and its dashboard cards
(`custom_components/basil/www/basil-cards.js`). Part of the Basil suite: start sessions in the hub
(`../Basil`), whose CLAUDE.md covers the suite, the API contract and the backlog.

* **Two halves.** The integration polls Basil Server with a service account's key and makes sensors and to-do
  entities, plus actions for automations. The cards only read those entities and call Home Assistant's own `todo.*` services, so the key never
  reaches the browser. The integration serves the cards itself and loads them on every dashboard
  (`frontend.py`): there's no Lovelace resource to add.
* **Matches grocy's own integration** (custom-components/grocy and its forks) where Basil has the feature:
  the same action names and fields (`services.py`), binary sensors, stock, recipe and meal-plan entities, and
  pictures through a signed proxy (`pictures.py`). Not batteries or tasks (Basil dropped them), and the calendar
  is built from Basil's data (`calendar.py`) because Basil Server doesn't serve grocy's iCal feed.
* **No Home Assistant imports in `api.py` or `shape.py`**, so they can be run against a real server on their own.
* **Module access**: an entity exists only for a module the account has View or more on; the to-do lists only
  take changes with Edit. A module that goes to None later makes its entities unavailable.
* **Calls**: every Basil Server call the integration makes is listed in the hub's `contract/test_home_assistant.py`.
  Add a new call there too.
* **Versions**: `version` in `manifest.json`, `version` in `pyproject.toml` and `BASIL_CARDS_VERSION` in the cards
  move together. A GitHub release tagged `v<version>` is what HACS offers.
* **Tests**: `uv run --python 3.13 --group test pytest` (Home Assistant needs Python 3.13 or newer). The cards have
  no tests: check them in `demo/index.html` (serve the repo root, open `/demo/`, add `?dark` for the dark theme).
