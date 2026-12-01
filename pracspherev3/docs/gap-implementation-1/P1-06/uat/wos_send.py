"""gap1 P1-06 Pass A only: send one message through PracWorkOS's real PracHub communications client.

Runs `app.modules.prachub.comms.send_message` from the worktree's pracworkos backend against the UAT PracHub, with the
UAT PracWorkOS service key. Prints PracHub's answer as JSON. Usage (PYTHONPATH = pracworkos/backend):
    HUB_URL=http://127.0.0.1:48330 HUB_SERVICE_KEY=<uat key> PRACAUTH_TENANT_ID=uat-tenant python wos_send.py <party_id> <template> <json vars>
"""
from __future__ import annotations

import asyncio
import json
import sys

from app.modules.prachub import comms


async def main() -> None:
    party, template, variables = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
    try:
        out = await comms.send_message({"channel": "email", "template_code": template, "variables": variables, "party_id": party,
                                        "source_record_type": "office_client", "source_record_id": "UAT-GAP1-P1-06-CLIENT"})
        print(json.dumps({"ok": True, "message": out}))
    except comms.CommsRefused as e:
        print(json.dumps({"ok": False, "code": e.code, "message": e.message}))


asyncio.run(main())
