"""Provision normalized 3NF/4NF tables for the dedicated discord_bot database.

Target database: `discord_bot` in project `club-os-prod`.
The production database `club_os` is STRICTLY UNTOUCHED.
"""

import os
import sys
import time

from appwrite.client import Client
from appwrite.exception import AppwriteException
from appwrite.services.tables_db import TablesDB

ENDPOINT = os.getenv("APPWRITE_ENDPOINT", "https://appwrite.alibks.dev/v1")
PROJECT_ID = os.getenv("APPWRITE_PROJECT_ID", "club-os-prod")
DATABASE_ID = os.getenv("APPWRITE_DATABASE_ID", "discord_bot")
API_KEY = os.getenv("APPWRITE_API_KEY", "")
if not API_KEY:
    raise SystemExit("APPWRITE_API_KEY is required")

client = Client().set_endpoint(ENDPOINT).set_project(PROJECT_ID).set_key(API_KEY)
tdb = TablesDB(client)

TABLES = [
    {
        "id": "discord_users",
        "name": "Discord Users",
        "columns": [
            ("string", "user_id", 36, True, None),
            ("string", "username", 100, True, None),
            ("string", "display_name", 100, False, None),
            ("string", "avatar_url", 500, False, None),
            ("boolean", "bot", None, False, False),
            ("datetime", "joined_at", None, False, None),
            ("datetime", "first_seen_at", None, False, None),
            ("datetime", "updated_at", None, False, None),
        ],
    },
    {
        "id": "member_verifications",
        "name": "Member Verifications",
        "columns": [
            ("string", "user_id", 36, True, None),
            ("string", "real_name", 100, False, None),
            ("string", "cursive_nickname", 100, False, None),
            ("string", "gender", 20, False, None),
            ("string", "birthday_date", 20, False, None),
            ("boolean", "is_verified", None, False, False),
            ("datetime", "verified_at", None, False, None),
            ("string", "verification_step", 30, False, "pending"),
            ("integer", "reminder_count", None, False, 0),
            ("datetime", "last_reminded_at", None, False, None),
            ("datetime", "threat_deadline", None, False, None),
        ],
    },
    {
        "id": "member_activity_stats",
        "name": "Member Activity Stats",
        "columns": [
            ("string", "user_id", 36, True, None),
            ("integer", "xp", None, False, 0),
            ("integer", "level", None, False, 0),
            ("integer", "messages_count", None, False, 0),
            ("integer", "voice_seconds", None, False, 0),
            ("datetime", "last_active_at", None, False, None),
        ],
    },
    {
        "id": "meetings",
        "name": "Meetings",
        "columns": [
            ("string", "meeting_id", 36, True, None),
            ("string", "channel_id", 36, True, None),
            ("string", "channel_name", 100, True, None),
            ("string", "host_user_id", 36, True, None),
            ("string", "topic", 255, True, None),
            ("string", "status", 30, True, "scheduled"),
            ("datetime", "started_at", None, False, None),
            ("datetime", "ended_at", None, False, None),
            ("text", "permission_snapshot", None, False, None),
        ],
    },
    {
        "id": "meeting_attendees",
        "name": "Meeting Attendees",
        "columns": [
            ("string", "attendance_id", 36, True, None),
            ("string", "meeting_id", 36, True, None),
            ("string", "user_id", 36, True, None),
            ("datetime", "joined_at", None, True, None),
            ("datetime", "left_at", None, False, None),
            ("integer", "duration_seconds", None, False, 0),
        ],
    },
    {
        "id": "moderation_actions",
        "name": "Moderation Actions",
        "columns": [
            ("string", "action_id", 36, True, None),
            ("string", "target_user_id", 36, True, None),
            ("string", "moderator_user_id", 36, True, None),
            ("string", "action_type", 30, True, None),
            ("string", "reason", 500, False, "No reason provided"),
            ("datetime", "created_at", None, True, None),
            ("datetime", "expires_at", None, False, None),
            ("boolean", "is_active", None, False, True),
        ],
    },
    {
        "id": "tasks",
        "name": "Tasks",
        "columns": [
            ("string", "task_id", 36, True, None),
            ("string", "title", 200, True, None),
            ("text", "description", None, False, None),
            ("string", "creator_user_id", 36, True, None),
            ("string", "assignee_user_id", 36, False, None),
            ("string", "status", 30, False, "todo"),
            ("string", "priority", 20, False, "medium"),
            ("datetime", "due_at", None, False, None),
            ("datetime", "created_at", None, True, None),
            ("datetime", "updated_at", None, False, None),
        ],
    },
    {
        "id": "events_and_competitions",
        "name": "Events and Competitions",
        "columns": [
            ("string", "item_id", 36, True, None),
            ("string", "item_type", 20, True, "event"),
            ("string", "title", 200, True, None),
            ("text", "description", None, False, None),
            ("string", "location", 200, False, None),
            ("datetime", "starts_at", None, True, None),
            ("datetime", "ends_at", None, False, None),
            ("string", "organizer_user_id", 36, True, None),
            ("string", "status", 30, False, "upcoming"),
        ],
    },
    {
        "id": "polls",
        "name": "Polls",
        "columns": [
            ("string", "poll_id", 36, True, None),
            ("string", "question", 255, True, None),
            ("string", "channel_id", 36, True, None),
            ("string", "message_id", 36, False, None),
            ("string", "creator_user_id", 36, True, None),
            ("boolean", "is_closed", None, False, False),
            ("datetime", "created_at", None, True, None),
            ("datetime", "expires_at", None, False, None),
        ],
    },
    {
        "id": "poll_options",
        "name": "Poll Options",
        "columns": [
            ("string", "option_id", 36, True, None),
            ("string", "poll_id", 36, True, None),
            ("string", "label", 200, True, None),
            ("integer", "vote_count", None, False, 0),
        ],
    },
    {
        "id": "tickets",
        "name": "Tickets",
        "columns": [
            ("string", "ticket_id", 36, True, None),
            ("string", "channel_id", 36, True, None),
            ("string", "creator_user_id", 36, True, None),
            ("string", "subject", 200, True, None),
            ("string", "status", 30, False, "open"),
            ("datetime", "created_at", None, True, None),
            ("datetime", "closed_at", None, False, None),
        ],
    },
    {
        "id": "minecraft_accounts",
        "name": "Minecraft Accounts",
        "columns": [
            ("string", "minecraft_id", 64, True, None),
            ("string", "ign", 50, True, None),
            ("string", "user_id", 36, False, None),
            ("datetime", "linked_at", None, False, None),
            ("boolean", "is_verified", None, False, False),
        ],
    },
    {
        "id": "system_settings",
        "name": "System Settings",
        "columns": [
            ("string", "setting_key", 100, True, None),
            ("text", "setting_value", None, True, None),
            ("datetime", "updated_at", None, True, None),
            ("string", "description", 255, False, None),
        ],
    },
]


def provision():
    print(f"Connecting to {ENDPOINT}, project {PROJECT_ID}, db {DATABASE_ID}...")
    existing_tables = {}
    try:
        tables_res = tdb.list_tables(database_id=DATABASE_ID, total=True)
        for t in tables_res.tables:
            existing_tables[t.id] = t
        print(f"Found {len(existing_tables)} existing table(s) in {DATABASE_ID}")
    except Exception as e:
        print(f"Failed to list tables: {e}")
        sys.exit(1)

    for defn in TABLES:
        tbl_id = defn["id"]
        tbl_name = defn["name"]
        
        if tbl_id not in existing_tables:
            print(f"Creating table '{tbl_id}' ({tbl_name})...")
            try:
                tdb.create_table(
                    database_id=DATABASE_ID,
                    table_id=tbl_id,
                    name=tbl_name,
                    enabled=True,
                    permissions=["read(\"users\")", "write(\"users\")"],
                )
                print(f"  -> Created table '{tbl_id}'")
                time.sleep(0.5)
            except Exception as e:
                print(f"  -> Failed to create table '{tbl_id}': {e}")
                continue
        else:
            print(f"Table '{tbl_id}' already exists.")

        # Check existing columns
        try:
            curr_table = tdb.get_table(database_id=DATABASE_ID, table_id=tbl_id)
            existing_cols = {col.key: col for col in curr_table.columns}
        except Exception as e:
            print(f"  -> Could not get table info: {e}")
            existing_cols = {}

        for col_type, col_key, size, required, default in defn["columns"]:
            if col_key in existing_cols:
                continue

            print(f"  Adding column '{col_key}' ({col_type})...")
            try:
                if col_type == "string":
                    tdb.create_string_column(
                        database_id=DATABASE_ID,
                        table_id=tbl_id,
                        key=col_key,
                        size=size or 255,
                        required=required,
                        default=default,
                    )
                elif col_type == "text":
                    tdb.create_text_column(
                        database_id=DATABASE_ID,
                        table_id=tbl_id,
                        key=col_key,
                        required=required,
                        default=default,
                    )
                elif col_type == "integer":
                    tdb.create_integer_column(
                        database_id=DATABASE_ID,
                        table_id=tbl_id,
                        key=col_key,
                        required=required,
                        default=default,
                    )
                elif col_type == "boolean":
                    tdb.create_boolean_column(
                        database_id=DATABASE_ID,
                        table_id=tbl_id,
                        key=col_key,
                        required=required,
                        default=default,
                    )
                elif col_type == "datetime":
                    tdb.create_datetime_column(
                        database_id=DATABASE_ID,
                        table_id=tbl_id,
                        key=col_key,
                        required=required,
                        default=default,
                    )
                print(f"    -> Added column '{col_key}'")
                time.sleep(0.4)
            except Exception as e:
                print(f"    -> Error creating column '{col_key}': {e}")

    print("\nDatabase provisioning completed successfully!")


if __name__ == "__main__":
    provision()
