# actions/db.py
import json
import re
import psycopg2
from psycopg2.extras import RealDictCursor
from psycopg2 import sql
from datetime import datetime
import uuid
from psycopg2.sql import Identifier

DB_CONFIG = {
    "dbname":   "bot_db_cfsd",
    "user":     "cfsd_cloudforce",
    "password": "cfsd_cloudforce",
    "host":     "localhost",
    "port":     "5432",
}

def get_conn():
    return psycopg2.connect(**DB_CONFIG, cursor_factory=RealDictCursor)

def put_conn(conn):
    try:
        conn.close()
    except:
        pass

# ------------------ default JSON specs ------------------

DEFAULT_SPEC = {
    "demo_requests": {
        "table": "demo_requests",
        "version": 1,
        "columns": [
            {"name": "id", "type": "SERIAL", "pk": True},
            {"name": "client_id", "type": "TEXT", "required": True},
            {"name": "service_type", "type": "TEXT", "required": True},
            {"name": "client_name", "type": "TEXT", "required": True},
            {"name": "client_email", "type": "TEXT", "required": True},
            {"name": "client_phone", "type": "TEXT", "required": True},
            {"name": "demo_date", "type": "DATE"},
            {"name": "demo_time", "type": "TIME"},
            {"name": "notes", "type": "TEXT"},
            {"name": "created_at", "type": "TIMESTAMP", "default": "now()"}
        ]
    },
    "customer_support": {
        "table": "support_tickets",
        "version": 1,
        "columns": [
            {"name": "id", "type": "SERIAL", "pk": True},
            {"name": "client_id", "type": "TEXT", "required": True},
            {"name": "ticket_subject", "type": "TEXT", "required": True},
            {"name": "ticket_description", "type": "TEXT", "required": True},
            {"name": "priority", "type": "TEXT"},
            {"name": "client_name", "type": "TEXT"},
            {"name": "client_email", "type": "TEXT"},
            {"name": "client_phone", "type": "TEXT"},
            {"name": "created_at", "type": "TIMESTAMP", "default": "now()"}
        ]
    },
    "pricing": {
        "table": "pricing",
        "version": 1,
        "columns": [
            {"name": "id", "type": "SERIAL", "pk": True},
            {"name": "client_id", "type": "TEXT", "required": True},
            {"name": "service_type", "type": "TEXT", "required": True},
            {"name": "plan_name", "type": "TEXT", "required": True},
            {"name": "price", "type": "NUMERIC", "required": True},
            {"name": "currency", "type": "TEXT", "default": "'INR'"},
            {"name": "features", "type": "TEXT"},
            {"name": "validity", "type": "TEXT"},
            {"name": "created_at", "type": "TIMESTAMP", "default": "now()"}
        ]
    }
}

# ------------------ helpers ------------------

def _safe_ident(s: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_]", "_", s)

def _client_schema_name(client_id: str) -> str:
    return f"client_{_safe_ident(client_id.lower())}"

def ensure_registry_and_schema(client_id: str, schema_key: str):
    """
    Ensure registry row and physical schema/table exist for client & schema_key.
    """
    if schema_key not in DEFAULT_SPEC:
        raise ValueError("Unknown schema_key: " + schema_key)

    conn = get_conn()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT schema_name, schema_structure, display_name, is_active, generic_id
                    FROM bot_generic_schema
                    WHERE client_id=%s AND schema_name=%s AND is_active=TRUE
                    LIMIT 1
                """, (client_id, _client_schema_name(client_id) + "_" + schema_key))
                row = cur.fetchone()

                if not row:
                    schema_name = _client_schema_name(client_id) + "_" + schema_key
                    display_name = " ".join([w.capitalize() for w in schema_key.split("_")])
                    schema_structure = DEFAULT_SPEC[schema_key]
                    generic_id = f"generic_{schema_key}_{uuid.uuid4().hex}"

                    cur.execute("""
                        INSERT INTO bot_generic_schema
                        (generic_id, client_id, is_active, display_name, schema_name, schema_structure)
                        VALUES (%s, %s, TRUE, %s, %s, %s::jsonb)
                        RETURNING schema_name, schema_structure, generic_id
                    """, (generic_id, client_id, display_name, schema_name, json.dumps(schema_structure)))
                    row = cur.fetchone()
                else:
                    schema_name = row["schema_name"]
                    schema_structure = row["schema_structure"]
                    generic_id = row["generic_id"]

        # create physical schema/table if not exists
        _ensure_physical_objects(schema_name, schema_structure)
        return {"schema_name": schema_name, "schema_structure": schema_structure, "generic_id": generic_id}
    finally:
        put_conn(conn)

def _ensure_physical_objects(schema_name: str, schema_structure: dict):
    table = schema_structure.get("table")
    cols = schema_structure.get("columns", [])

    conn = get_conn()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(schema_name)))

                column_sqls = []
                pk_cols = []
                for col in cols:
                    name = col["name"]
                    typ  = col["type"]
                    default = col.get("default")
                    is_pk = col.get("pk", False)

                    part = sql.SQL("{} {}").format(sql.Identifier(name), sql.SQL(typ))
                    if default:
                        part = sql.SQL("{} DEFAULT {}").format(part, sql.SQL(default))
                    column_sqls.append(part)
                    if is_pk:
                        pk_cols.append(sql.Identifier(name))

                if pk_cols:
                    create_stmt = sql.SQL("CREATE TABLE IF NOT EXISTS {}.{} ({}, PRIMARY KEY ({}))").format(
                        sql.Identifier(schema_name),
                        sql.Identifier(table),
                        sql.SQL(", ").join(column_sqls),
                        sql.SQL(", ").join(pk_cols)
                    )
                else:
                    create_stmt = sql.SQL("CREATE TABLE IF NOT EXISTS {}.{} ({})").format(
                        sql.Identifier(schema_name),
                        sql.Identifier(table),
                        sql.SQL(", ").join(column_sqls)
                    )

                cur.execute(create_stmt)
    finally:
        put_conn(conn)

# ------------------ write bot_report ------------------

def write_bot_report(client_id: str, generic_id: str, report_payload: dict):
    """
    Insert an event into central bot_report table using generic_id.
    """
    conn = get_conn()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO bot_report (client_id, generic_id, report_data)
                    VALUES (%s, %s, %s::jsonb)
                """, (client_id, generic_id, json.dumps(report_payload)))
    finally:
        put_conn(conn)

# ------------------ save functions ------------------

def save_submission(submission: dict, client_id: str, schema_key: str):
    """
    Generic save for demo_requests, customer_support, pricing.
    Saves into client-specific table + central bot_report (generic_id)
    """
    registry = ensure_registry_and_schema(client_id, schema_key)
    schema_name = registry["schema_name"]
    table_name = registry["schema_structure"].get("table")
    generic_id = registry["generic_id"]

    conn = get_conn()
    try:
        with conn:
            with conn.cursor() as cur:
                # ---------------- demo_requests ----------------
                if schema_key == "demo_requests":
                    cur.execute(
                        sql.SQL("""
                            INSERT INTO {}.{} 
                            (client_id, service_type, client_name, client_email, client_phone, demo_date, demo_time, notes)
                            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                            RETURNING id
                        """).format(sql.Identifier(schema_name), sql.Identifier(table_name)),
                        (
                            submission["client_id"],
                            submission["service_type"],
                            submission["client_name"],
                            submission["client_email"],
                            submission["client_phone"],
                            submission.get("demo_date"),
                            submission.get("demo_time"),
                            submission.get("notes", "")
                        )
                    )
                # --------------- customer_support ---------------
                elif schema_key == "customer_support":
                    cur.execute(
                        sql.SQL("""
                            INSERT INTO {}.{}
                            (client_id, ticket_subject, ticket_description, priority, client_name, client_email, client_phone)
                            VALUES (%s,%s,%s,%s,%s,%s,%s)
                            RETURNING id
                        """).format(sql.Identifier(schema_name), sql.Identifier(table_name)),
                        (
                            submission["client_id"],
                            submission.get("ticket_subject"),
                            submission.get("ticket_description"),
                            submission.get("priority"),
                            submission.get("client_name"),
                            submission.get("client_email"),
                            submission.get("client_phone")
                        )
                    )
                # ---------------- pricing ----------------
                elif schema_key == "pricing":
                    cur.execute(
                        sql.SQL("""
                            INSERT INTO {}.{}
                            (client_id, plan_name, price, currency, features, validity)
                            VALUES (%s,%s,%s,%s,%s,%s)
                            RETURNING id
                        """).format(sql.Identifier(schema_name), sql.Identifier(table_name)),
                        (
                            submission["client_id"],
                            submission["plan_name"],
                            submission["price"],
                            submission.get("currency", "INR"),
                            submission.get("features", ""),
                            submission.get("validity", "")
                        )
                    )
                else:
                    raise ValueError("Unsupported schema_key")

                new_id = cur.fetchone()["id"]

                # ---------------- central bot_report ----------------
                cur.execute("""
                    INSERT INTO bot_report (client_id, generic_id, report_data)
                    VALUES (%s, %s, %s::jsonb)
                """, (client_id, generic_id, json.dumps({
                    "table": table_name,
                    "row_id": new_id,
                    "payload": submission,
                    "saved_at": datetime.utcnow().isoformat() + "Z"
                })))
    finally:
        put_conn(conn)
