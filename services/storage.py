import json, os
from pathlib import Path
DATA_FILE=Path(os.getenv("DATA_FILE","/tmp/sancak_pdf_users.json"))
def load_users():
    try: return set(json.loads(DATA_FILE.read_text()))
    except Exception: return set()
def save_user(user_id):
    users=load_users(); users.add(int(user_id)); DATA_FILE.parent.mkdir(parents=True,exist_ok=True); DATA_FILE.write_text(json.dumps(sorted(users))); return len(users)
def user_count(): return len(load_users())
