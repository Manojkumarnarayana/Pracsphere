"""Start/stop the pracSI app pracMCP. Usage: py -3.13 pracMCP.py [start|stop|restart|status] [--mode docker] [--only api,web] [--with devstack] [--migrate] [--dry-run]. Definition: ../apps.json"""
from _common import main_for

if __name__ == "__main__":
    main_for("pracMCP")
