"""
Shutdown callbacks for the whole program: functions that must run when it ends, whether by Ctrl-C, a termination
signal (SIGTERM; SIGHUP is PyCharm's stop button; Ctrl-Break on Windows) or normally.

Works on Linux, macOS and Windows; signals a system does not have (SIGHUP and SIGALRM on Windows) are left out.

    register_exit_callback(robot.stop, priority=10)    # a higher priority runs earlier

How it behaves:

- Importing this module changes nothing. The signal handler is installed when the first callback is registered
  from the main thread, or by install_exit_handler().
- It is installed only for signals that still have Python's default handler. A handler the program installed
  itself is never replaced; a warning then says that the callbacks run on a normal exit, or when that handler
  calls run_exit_callbacks().
- All copies of this module in one process (bilbolab_gui.utils.exit, BilboLab's core.utils.exit, ...) share one
  list of callbacks and one handler. All callbacks run, ordered by priority, whichever copy was imported first.
- On a signal the callbacks run once, then the process ends at once (os._exit), so no thread can keep it alive.
  On a normal end they run from atexit, and the exit code is kept.
- Each callback gets at most CALLBACK_TIMEOUT seconds, all of them together at most TOTAL_TIMEOUT. Errors and
  timeouts are always printed, never swallowed.

Methods of objects are kept as weak references: the method of an object that was deleted is not called.
"""
import atexit
import os
import signal
import sys
import threading
import time
import types
import weakref

CALLBACK_TIMEOUT = 3.0      # seconds for one callback
TOTAL_TIMEOUT = 10.0        # seconds for all of them

DEBUG_OUTPUTS = False

_SIGNALS = tuple(getattr(signal, name) for name in ('SIGINT', 'SIGTERM', 'SIGHUP', 'SIGBREAK') if hasattr(signal, name))
_SHARED_NAME = '_bilbolab_exit_registry'


# === SHARED STATE =====================================================================================================
def _shared():
    """The state all copies of this module use, kept in sys.modules so every copy finds the same one."""
    state = sys.modules.get(_SHARED_NAME)
    if state is None:
        state = types.ModuleType(_SHARED_NAME, 'Shutdown callbacks shared by all copies of the exit module')
        state.version = 1
        state.callbacks = []        # (priority, order of registration, weak reference)
        state.counter = 0
        state.lock = threading.RLock()
        state.done = False          # the callbacks were started
        state.finished = False      # ... and are through
        state.atexit = False        # the atexit hook is registered
        state.warned = False        # the warning about a foreign handler was printed
        sys.modules[_SHARED_NAME] = state
    return state


_state = _shared()


def _log(text):
    print(f"[exit] {text}", file=sys.stderr, flush=True)


# === REGISTERING ======================================================================================================
def register_exit_callback(callback, priority=1):
    """
    Register a function that runs once when the program ends. It is called without arguments.

    :param callback: a function, or a method of an object (kept as a weak reference: when the object is deleted,
                     its method is not called)
    :param priority: higher runs earlier; equal priorities run in the order they were registered
    """
    if not callable(callback):
        raise ValueError("Provided callback is not callable.")
    # Methods of objects are held weakly, so registering does not keep an object alive. Plain functions (also
    # lambdas and local functions, which nothing else may hold) are kept.
    try:
        if getattr(callback, '__self__', None) is not None and not isinstance(callback.__self__, types.ModuleType):
            reference = weakref.WeakMethod(callback)
        else:
            reference = lambda: callback  # noqa: E731
    except TypeError:
        reference = lambda: callback  # noqa: E731

    with _state.lock:
        _state.counter += 1
        _state.callbacks.append((priority, _state.counter, reference))
    if DEBUG_OUTPUTS:
        _log(f"registered {_name(callback)} (priority {priority})")

    if threading.current_thread() is threading.main_thread():
        install_exit_handler()


def install_exit_handler() -> bool:
    """
    Install the handler for Ctrl-C, SIGTERM and SIGHUP where Python's default is still in place, and the atexit
    hook. Must be called from the main thread. Returns False if another handler was found and left in place.
    """
    if threading.current_thread() is not threading.main_thread():
        return False
    with _state.lock:
        if not _state.atexit:
            atexit.register(_on_normal_exit)
            _state.atexit = True
        foreign = []
        for sig in _SIGNALS:
            current = signal.getsignal(sig)
            if getattr(current, '_bilbolab_exit', False):
                continue                                    # ours, possibly installed by another copy
            if current in (signal.default_int_handler, signal.SIG_DFL, None):
                signal.signal(sig, _on_signal)
            elif current is signal.SIG_IGN:
                continue                                    # ignored on purpose (e.g. SIGHUP under nohup)
            else:
                foreign.append(signal.Signals(sig).name)
        if foreign and not _state.warned:
            _state.warned = True
            _log(f"The program has its own handler for {', '.join(foreign)} and it is left in place. Registered "
                 f"shutdown callbacks run on a normal exit, or when that handler calls run_exit_callbacks().")
        return not foreign


# === RUNNING ==========================================================================================================
def run_exit_callbacks() -> bool:
    """
    Run all registered callbacks once, highest priority first. Safe to call from any thread and from a signal
    handler of your own. Returns False if they had already run.
    """
    with _state.lock:
        if _state.done:
            return False
        _state.done = True
        entries = sorted(_state.callbacks, key=lambda entry: (-entry[0], entry[1]))

    deadline = time.monotonic() + TOTAL_TIMEOUT
    for priority, _, reference in entries:
        try:
            callback = reference()
        except Exception:
            callback = None
        if callback is None:
            continue
        name = _name(callback)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            _log(f"no time left ({TOTAL_TIMEOUT:.0f} s for all): {name} was not called")
            continue
        if DEBUG_OUTPUTS:
            _log(f"calling {name} (priority {priority})")
        _call(callback, name, min(CALLBACK_TIMEOUT, remaining))
    _state.finished = True
    return True


class _Timeout(Exception):
    pass


def _raise_timeout(signum, frame):
    raise _Timeout()


def _call(callback, name, timeout):
    """Call one callback with a time limit; report errors and timeouts."""
    alarm = (threading.current_thread() is threading.main_thread() and hasattr(signal, 'setitimer')
             and hasattr(signal, 'SIGALRM'))       # not on Windows: there the helper thread below is used
    if alarm:
        # main thread (signal handler, atexit): a timer signal interrupts a callback that takes too long
        previous = signal.signal(signal.SIGALRM, _raise_timeout)
        signal.setitimer(signal.ITIMER_REAL, timeout)
        try:
            callback()
        except _Timeout:
            _log(f"{name} did not finish within {timeout:.1f} s; going on without it")
        except BaseException as e:
            _log(f"{name} failed: {type(e).__name__}: {e}")
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous)
        return

    # another thread: run it in a helper thread and stop waiting after the timeout
    errors = []

    def target():
        try:
            callback()
        except BaseException as e:
            errors.append(e)

    helper = threading.Thread(target=target, name=f'exit: {name}', daemon=True)
    helper.start()
    helper.join(timeout)
    if helper.is_alive():
        _log(f"{name} did not finish within {timeout:.1f} s; going on without it")
    elif errors:
        _log(f"{name} failed: {type(errors[0]).__name__}: {errors[0]}")


def _name(callback):
    owner = getattr(callback, '__self__', None)
    name = getattr(callback, '__qualname__', None) or repr(callback)
    if owner is not None and getattr(owner, 'id', None) is not None:
        return f"{name} ({owner.id})"
    return name


# === ENDING ===========================================================================================================
def _on_signal(signum, frame):
    """Ctrl-C, SIGTERM, SIGHUP: run the callbacks, then end the process at once."""
    if _state.done and not _state.finished:
        return              # a second signal while they run: let them finish (they have time limits)
    if DEBUG_OUTPUTS:
        _log(f"signal {signal.Signals(signum).name}")
    run_exit_callbacks()
    os._exit(0)


_on_signal._bilbolab_exit = True


def _on_normal_exit():
    """atexit: the program ends normally (or with sys.exit); Python then sets the exit code itself."""
    run_exit_callbacks()


def exit_program(exit_code: int = 0, *, force: bool = True) -> None:
    """
    End the program from any thread: run the callbacks once, then end the process.

    :param force: True ends with os._exit(exit_code), so no thread keeps the process alive; False raises SystemExit
    """
    run_exit_callbacks()
    if force:
        os._exit(exit_code)
    raise SystemExit(exit_code)


def infinite_loop():
    """Block the calling thread forever, sleeping in 1-second intervals."""
    while True:
        time.sleep(1)
