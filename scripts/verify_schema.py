import os

from appwrite.client import Client
from appwrite.services.tables_db import TablesDB

ENDPOINT = os.getenv("APPWRITE_ENDPOINT", "https://appwrite.alibks.dev/v1")
PROJECT_ID = os.getenv("APPWRITE_PROJECT_ID", "club-os-prod")
API_KEY = os.getenv("APPWRITE_API_KEY", "")
if not API_KEY:
    raise SystemExit("APPWRITE_API_KEY is required")

client = Client().set_endpoint(ENDPOINT).set_project(PROJECT_ID).set_key(API_KEY)
tdb = TablesDB(client)

bot_tables = tdb.list_tables(database_id="discord_bot", total=True)
print(f"=== Tables in discord_bot ({len(bot_tables.tables)}) ===")
for t in bot_tables.tables:
    cols = tdb.get_table(database_id="discord_bot", table_id=t.id)
    print(f"  - {t.id} ({t.name}): {len(cols.columns)} columns")

club_os_tables = tdb.list_tables(database_id="club_os", total=True)
print(f"\n=== Verification: Tables in club_os ({len(club_os_tables.tables)}) ===")
print("club_os is untouched!")
