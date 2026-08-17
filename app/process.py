import os
import signal
import sys
import traceback

from app.errors import ExitShell, LoopControl, ReturnFunction
from app.jobs import exit_code

RESET_SIGNALS = (signal.SIGPIPE, signal.SIGINT, signal.SIGQUIT, signal.SIGTSTP, signal.SIGTTIN, signal.SIGTTOU)


def fork_child(action):
    sys.stdout.flush()
    sys.stderr.flush()
    pid = os.fork()
    if pid:
        return pid
    status = 1
    try:
        for number in RESET_SIGNALS:
            signal.signal(number, signal.SIG_DFL)
        status = action()
    except (ExitShell, ReturnFunction) as request:
        status = request.status
    except LoopControl:
        status = 0
    except BaseException:
        traceback.print_exc()
    finally:
        os._exit((status or 0) & 0xFF)


def wait_for(pid):
    while True:
        try:
            return exit_code(os.waitpid(pid, 0)[1])
        except (InterruptedError, KeyboardInterrupt):
            continue
        except ChildProcessError:
            return 127
