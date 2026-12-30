"""Create a thread-safe PostgreSQL checkpoint saver for LangGraph."""

from sqlalchemy.engine import make_url

from app.config import DATABASE_URL


def create_postgres_checkpointer():
    """Open a small psycopg pool and initialize LangGraph checkpoint tables."""
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is required for persistent graph checkpoints.")

    from langgraph.checkpoint.postgres import PostgresSaver
    from psycopg.rows import dict_row
    from psycopg_pool import ConnectionPool

    url = make_url(DATABASE_URL)
    if url.drivername.startswith("postgresql+"):
        url = url.set(drivername="postgresql")
    elif url.drivername == "postgres":
        url = url.set(drivername="postgresql")
    conninfo = url.render_as_string(hide_password=False)

    pool = ConnectionPool(
        conninfo=conninfo,
        kwargs={
            "autocommit": True,
            "row_factory": dict_row,
            "prepare_threshold": 0,
        },
        min_size=1,
        max_size=5,
        open=False,
    )
    try:
        pool.open(wait=True)
        checkpointer = PostgresSaver(pool)
        checkpointer.setup()
        return pool, checkpointer
    except Exception:
        pool.close()
        raise
