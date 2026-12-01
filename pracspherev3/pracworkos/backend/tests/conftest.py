"""Shared pytest setup."""

import asyncio
import sys

# psycopg async cannot run on the Windows Proactor loop (the app itself runs uvicorn with
# --loop asyncio:SelectorEventLoop); tests that start the full app lifespan need the same.
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
