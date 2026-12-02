import os
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_IDS = {int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()}
MAX_DOWNLOAD_MB = int(os.getenv("MAX_DOWNLOAD_MB", "45"))
MAX_PHOTOS = int(os.getenv("MAX_PHOTOS", "20"))
