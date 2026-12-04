import logging
import os
import sys
import time

from storage import Store
from workflow import execute


def main():
    logging.basicConfig(level=logging.INFO)
    store=Store()
    if len(sys.argv)==3:
        done=execute(store,*sys.argv[1:])
        return 1 if not done and store.get(sys.argv[1])["state"]=="failed" else 0
    if store.cloud:
        raise SystemExit("Cloud worker requires version and run IDs.")
    while True:
        pending=store.pending_local()
        for v in pending:
            if v["state"]=="queued" or time.time()-v["job"]["updated"]>=7200:
                execute(store,v["id"],v["job"]["id"])
        time.sleep(1)


if __name__=="__main__":
    sys.exit(main())

