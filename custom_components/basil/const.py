"""Constants for the Basil integration."""

DOMAIN = "basil"
NAME = "Basil"

CONF_DUE_SOON_DAYS = "due_soon_days"
CONF_MEAL_DAYS = "meal_days"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_CHORE_DONE_BY = "chore_done_by"
CONF_VERIFY_SSL = "verify_ssl"

# Who a chore ticked off in Home Assistant is recorded as done by
DONE_BY_ASSIGNED = "assigned"  # whoever's turn it was
DONE_BY_ACCOUNT = "account"  # the service account

DEFAULT_DUE_SOON_DAYS = 5
DEFAULT_MEAL_DAYS = 7
DEFAULT_SCAN_INTERVAL = 60  # seconds
DEFAULT_CHORE_DONE_BY = DONE_BY_ASSIGNED

# The modules this integration shows, as Basil Server names them in /api/basil/me/modules
MODULE_STOCK = "stock"
MODULE_SHOPPING = "shopping_list"
MODULE_RECIPES = "recipes"
MODULE_MEAL_PLAN = "meal_plan"
MODULE_CHORES = "chores"
MODULES = (MODULE_STOCK, MODULE_SHOPPING, MODULE_RECIPES, MODULE_MEAL_PLAN, MODULE_CHORES)

# Where the cards are served from
CARDS_PATH = "/basil_cards"
CARDS_URL = f"{CARDS_PATH}/basil-cards.js"

# Pictures of products and recipes, fetched with the key so the dashboard needn't have it
PICTURES_URL = "/api/basil/pictures"
PICTURE_GROUPS = ("productpictures", "recipepictures")
