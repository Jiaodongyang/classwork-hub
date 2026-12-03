from sqlalchemy import inspect
from sqlalchemy.engine import Engine


EXPECTED_TABLES = {
    "announcements",
    "assignments",
    "class_members",
    "classes",
    "favorites",
    "papers",
    "submissions",
    "users",
}


def test_all_eight_business_tables_are_created(db_engine: Engine) -> None:
    table_names = set(inspect(db_engine).get_table_names())

    assert EXPECTED_TABLES <= table_names
