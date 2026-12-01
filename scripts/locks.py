"""How many locks one build of the schema holds at its peak, and how many the server has room for.

    python scripts/locks.py

A table made in a transaction is locked until the transaction ends, and so are its indexes, its
sequences and its types: `create_all` builds the whole schema in one transaction, and holds a lock
for every object in it at the end. Postgres keeps every lock in one table in shared memory, sized
when the server starts — `max_locks_per_transaction` for each connection the server can have, not
for each transaction: one transaction may take more, while the others leave room.

The build here is the template's, in a database of its own, dropped after; meanwhile a second
connection counts the rows of `pg_locks`.
"""
import asyncio
import sys

from pathlib import Path

import asyncpg

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.harness import database                                                              # noqa: E402

SETTINGS = [
    'max_locks_per_transaction', 'max_connections', 'max_prepared_transactions',
    'autovacuum_worker_slots', 'max_worker_processes', 'max_wal_senders',
]


async def main() -> None:
    watcher = await asyncpg.connect(database._server())
    for name in SETTINGS:
        print(f'{name:28} {await watcher.fetchval(f"SHOW {name}")}')

    build = asyncio.create_task(database.create_template())
    peak = 0
    while not build.done():
        peak = max(peak, await watcher.fetchval('SELECT count(*) FROM pg_locks'))
        await asyncio.sleep(0.005)
    await build
    await database.drop_template()
    await watcher.close()
    print(f'{"locks at the peak of a build":28} {peak}')


if __name__ == '__main__':
    asyncio.run(main())
