"""Alembic migration environment for CodeVouch audit database (C7)."""

from __future__ import annotations

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from backend.audit.db import AuditBase, assert_not_pagila_url

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

env_url = os.getenv("APP_DATABASE_URL", "").strip()
if env_url:
    config.set_main_option("sqlalchemy.url", assert_not_pagila_url(env_url))
else:
    assert_not_pagila_url(config.get_main_option("sqlalchemy.url") or "")

target_metadata = AuditBase.metadata


def run_migrations_offline() -> None:
    url = assert_not_pagila_url(config.get_main_option("sqlalchemy.url") or "")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    section = config.get_section(config.config_ini_section, {})
    assert_not_pagila_url(section.get("sqlalchemy.url", ""))
    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
