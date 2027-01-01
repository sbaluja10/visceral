"""Set limits in a fresh process, then replace it with the native parser."""
import os
from pathlib import Path
import resource
import sys


def cap(kind, ceiling):
    soft, hard = resource.getrlimit(kind)
    if soft == resource.RLIM_INFINITY or soft > ceiling:
        resource.setrlimit(kind, (ceiling, hard))


if __name__ == "__main__":
    cap(resource.RLIMIT_CORE, 0)
    cap(resource.RLIMIT_FSIZE, 16 << 20)
    if sys.platform == "linux":
        cap(resource.RLIMIT_AS, 512 << 20)
    worker = str(Path(__file__).with_name("crawler-worker"))
    os.execv(worker, [worker])
