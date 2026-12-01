"""pracBrowser: the Tauri desktop browser plus its backend (api, web console, then the desktop window). Usage: py -3.13 pracBrowser.py [start|stop|restart|status] [--mode docker] [--only api,web] [--with devstack] [--migrate] [--dry-run]. Definition: ../apps.json"""
from _common import main_for

if __name__ == "__main__":
    main_for("pracBrowser")
