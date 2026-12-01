import os
from pathlib import Path

from openpilot.common.basedir import BASEDIR

_sim_root = os.environ.get("FROGPILOT_SIM_ROOT")
_DATA_ROOT = Path(_sim_root) / "data" if _sim_root else Path("/data")
_CACHE_ROOT = Path(_sim_root) / "cache" if _sim_root else Path("/cache")
_PERSIST_ROOT = Path(_sim_root) / "persist" if _sim_root else Path("/persist")

ACTIVE_THEME_PATH = Path(BASEDIR) / "frogpilot/assets/active_theme"
HOLIDAY_THEMES_PATH = Path(BASEDIR) / "frogpilot/assets/holiday_themes"
MODELS_FOLDER = "openpilot-0_10_3"
MODELS_PATH = _DATA_ROOT / "models" / MODELS_FOLDER
MODELS_LIST_PATH = MODELS_PATH / "models.json"
MODEL_RUNNERS_PATH = Path(BASEDIR) / "frogpilot/common/model_runners"
RANDOM_EVENTS_PATH = Path(BASEDIR) / "frogpilot/assets/random_events"
RESVG_PATH = Path(BASEDIR) / "frogpilot/third_party/resvg/resvg"
STOCK_MODEL_PATH = Path(BASEDIR) / "selfdrive/modeld/models"
STOCK_SOUNDS_PATH = Path(BASEDIR) / "selfdrive/assets/sounds"
STOCK_THEME_PATH = Path(BASEDIR) / "frogpilot/assets/stock_theme"
STOCK_THEME_COLORS_PATH = STOCK_THEME_PATH / "colors/colors.json"
THEME_COLORS_PATH = ACTIVE_THEME_PATH / "colors/colors.json"
THEME_IMAGE_EXTENSIONS = (".gif", ".png", ".svg")
THEME_RENDERS_PATH = _DATA_ROOT / "theme_renders"
THEME_SAVE_PATH = _DATA_ROOT / "themes"
STEERING_WHEELS_PATH = THEME_SAVE_PATH / "steering_wheels"
THEME_PACKS_PATH = THEME_SAVE_PATH / "theme_packs"
FROG_THEME_PATH = THEME_PACKS_PATH / "frog"
THEME_SIZES_PATH = THEME_SAVE_PATH / "theme_sizes.json"

BACKUP_PATH = _CACHE_ROOT / "on_backup"
FROGPILOT_BACKUPS = _DATA_ROOT / "backups"
PARAMS_BACKUP_PATH = Path("/dev/shm/params_backup")
PARAMS_CACHE_PATH = _CACHE_ROOT / "params"
RESTORE_TEMP_PATH = _DATA_ROOT / "restore_temp"
TOGGLE_BACKUPS = _DATA_ROOT / "toggle_backups"

BOOTED_PATH = Path("/tmp/booted")

BOOT_LOGO_PATH = Path("/usr/comma/bg.jpg")
FROGPILOT_BOOT_LOGO_PATH = Path(BASEDIR) / "frogpilot/assets/other_images/frogpilot_boot_logo.jpg"
SPEED_LIMIT_SIGNS_PATH = Path(BASEDIR) / "frogpilot/assets/speed_limit_signs"
STOCK_BOOT_LOGO_PATH = Path(BASEDIR) / "frogpilot/assets/other_images/stock_bg.jpg"
STOP_SIGN_PATH = Path(BASEDIR) / "frogpilot/assets/other_images/stop_sign.png"

BORDERS_PATH = Path(BASEDIR) / "frogpilot/assets/borders.json"
# City data from GeoNames (https://www.geonames.org/), CC BY 4.0
CITIES_PATH = Path(BASEDIR) / "frogpilot/assets/cities.json"
STATS_DICTIONARY_PATH = Path(BASEDIR) / "frogpilot/assets/stats_dictionary.txt"

ERROR_LOGS_PATH = _DATA_ROOT / "error_logs"
ERROR_LOG_PATH = ERROR_LOGS_PATH / "error.txt"
SCREEN_RECORDINGS_PATH = _DATA_ROOT / "media/screen_recordings"
SENTRY_QUEUE_PATH = _DATA_ROOT / "sentry_queue"
SPEED_LIMIT_CAPTURES_PATH = _DATA_ROOT / "media/speed_limit_captures"
SWAGLOG_ERROR_PATH = Path("/dev/shm/swaglog_error")
TELEMETRY_SCHEMAS_PATH = _DATA_ROOT / "telemetry_schemas"
TMUX_LOGS_PATH = _DATA_ROOT / "tmux_logs"

FROGPILOT_PANELS_PATH = Path(BASEDIR) / "frogpilot/ui/qt/offroad"
FROGPILOT_UI_DIR = Path(BASEDIR) / "frogpilot/ui"
STOCK_PANELS_PATH = Path(BASEDIR) / "selfdrive/ui/qt"

FROGS_GO_MOO_PATH = _PERSIST_ROOT / "frogsgomoo.py"

HD_LOGS_PATH = _DATA_ROOT / "media/0/realdata_HD"
HD_PATH = _CACHE_ROOT / "use_HD"

KONIK_LOGS_PATH = _DATA_ROOT / "media/0/realdata_konik"
KONIK_PATH = _CACHE_ROOT / "use_konik"

LOG_ROOTS = (_DATA_ROOT / "media/0/realdata", HD_LOGS_PATH, KONIK_LOGS_PATH)

MAPD_DOWNLOAD_MENU_PATH = Path(BASEDIR) / "mapd_download_menu.json"
MAPS_PATH = _DATA_ROOT / "media/0/osm/offline"

NNFF_MODELS_PATH = Path(BASEDIR) / "frogpilot/assets/nnff_models"

NOT_VETTED_PATH = _DATA_ROOT / "openpilot/not_vetted"

OLD_OPENPILOT = _DATA_ROOT / "safe_staging/old_openpilot"

SPEED_LIMIT_FILLER_IMAGES_PATH = _DATA_ROOT / "speed_limit_filler_images"
SPEED_LIMIT_FILLER_PATH = _DATA_ROOT / "speed_limit_filler.json"
SPEED_LIMIT_FILLER_PENDING_IMAGES_PATH = SPEED_LIMIT_FILLER_IMAGES_PATH / "pending"

SPEED_LIMIT_READER_BUNDLED_PATH = Path(BASEDIR) / "frogpilot/assets/models"
SPEED_LIMIT_READER_MODEL_PATH = _DATA_ROOT / "speed_limit_reader_model"
SPEED_LIMIT_READER_MANIFEST_PATH = SPEED_LIMIT_READER_MODEL_PATH / "manifest.json"

TAILSCALE_PATH = _DATA_ROOT / "tailscale"
TAILSCALED_PATH = TAILSCALE_PATH / "tailscaled"
TAILSCALE_SOCKET_PATH = TAILSCALE_PATH / "tailscaled.sock"
TAILSCALE_STATE_PATH = TAILSCALE_PATH / "state"

THE_POND_ASSETS_PATH = Path(BASEDIR) / "frogpilot/system/the_pond/assets"
THE_POND_PATH = _DATA_ROOT / "the_pond"
THE_POND_DRIVES_PATH = THE_POND_PATH / "drives"
THE_POND_THUMBNAILS_PATH = THE_POND_PATH / "thumbnails"
THE_POND_VIDEOS_PATH = THE_POND_PATH / "videos"

WIDGET_ICONS_PATH = Path(BASEDIR) / "frogpilot/assets/widget_icons"
