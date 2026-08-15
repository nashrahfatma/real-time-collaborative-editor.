"""
db.py
------------------------------------------------------------
Small helper module that handles the MySQL connection.
Keeping this in its own file means app.py doesn't need to
worry about connection details — it just calls get_connection().
------------------------------------------------------------
"""

import os
import mysql.connector

# ----------------------------------------------------------------
# For local development, this reads your LOCAL_* values below.
# When deployed (e.g. on Railway), it instead reads the real
# database credentials from environment variables that the
# hosting platform sets automatically — so no password ever
# needs to be written into this file or pushed to GitHub.
# ----------------------------------------------------------------
LOCAL_DB_HOST = "localhost"
LOCAL_DB_USER = "root"
LOCAL_DB_PASSWORD = "root"          # <-- your local MySQL password
LOCAL_DB_NAME = "realtime_editor"

DB_CONFIG = {
    "host": os.environ.get("MYSQLHOST", LOCAL_DB_HOST),
    "user": os.environ.get("MYSQLUSER", LOCAL_DB_USER),
    "password": os.environ.get("MYSQLPASSWORD", LOCAL_DB_PASSWORD),
    "database": os.environ.get("MYSQLDATABASE", LOCAL_DB_NAME),
    "port": int(os.environ.get("MYSQLPORT", 3306)),
}


def get_connection():
    """
    Opens and returns a new MySQL connection using the settings above.
    Every function that needs the database calls this to get a fresh
    connection, then closes it when done.
    """
    return mysql.connector.connect(**DB_CONFIG)