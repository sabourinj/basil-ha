"""Constants for the Basil integration."""

DOMAIN = "basil"
NAME = "Basil"

CONF_DUE_SOON_DAYS = "due_soon_days"
CONF_MEAL_DAYS = "meal_days"
CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_DUE_SOON_DAYS = 5
DEFAULT_MEAL_DAYS = 7
DEFAULT_SCAN_INTERVAL = 60  # seconds

# The modules this integration shows, as Basil Server names them in /api/basil/me/modules
MODULE_STOCK = "stock"
MODULE_SHOPPING = "shopping_list"
MODULE_MEAL_PLAN = "meal_plan"
MODULE_CHORES = "chores"
MODULES = (MODULE_STOCK, MODULE_SHOPPING, MODULE_MEAL_PLAN, MODULE_CHORES)

# Where the cards are served from
CARDS_PATH = "/basil_cards"
CARDS_URL = f"{CARDS_PATH}/basil-cards.js"
