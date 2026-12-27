"""Tests for SystemExit and KeyboardInterrupt handling in exception_hook."""

import subprocess
import sys

import pytest

import friendly_traceback


@pytest.mark.parametrize(
    ("exit_arg", "expected_code"),
    [
        (0, 0),
        (2, 2),
        ("error message", "error message"),
        (None, None),
    ],
)
def test_exception_hook_preserves_system_exit(exit_arg, expected_code):
    original = SystemExit(exit_arg)
    with pytest.raises(SystemExit) as exc_info:
        try:
            raise original
        except BaseException:
            friendly_traceback.session.exception_hook(*sys.exc_info())

    assert exc_info.value is original
    assert exc_info.value.code == expected_code


def test_exception_hook_preserves_empty_system_exit():
    original = SystemExit()
    with pytest.raises(SystemExit) as exc_info:
        try:
            raise original
        except BaseException:
            friendly_traceback.session.exception_hook(*sys.exc_info())

    assert exc_info.value is original
    assert exc_info.value.code is None
    assert exc_info.value.args == ()


def test_exception_hook_preserves_system_exit_subclass():
    class CustomExit(SystemExit):
        pass

    original = CustomExit(3)
    with pytest.raises(CustomExit) as exc_info:
        try:
            raise original
        except BaseException:
            friendly_traceback.session.exception_hook(*sys.exc_info())

    assert exc_info.value is original
    assert exc_info.value.code == 3


@pytest.mark.parametrize(
    ("args",),
    [
        ((),),
        (("interrupted",),),
        ((1, 2),),
    ],
)
def test_exception_hook_preserves_keyboard_interrupt(args):
    original = KeyboardInterrupt(*args)
    with pytest.raises(KeyboardInterrupt) as exc_info:
        try:
            raise original
        except BaseException:
            friendly_traceback.session.exception_hook(*sys.exc_info())

    assert exc_info.value is original
    assert exc_info.value.args == args


def test_exception_hook_preserves_keyboard_interrupt_subclass():
    class CustomInterrupt(KeyboardInterrupt):
        pass

    original = CustomInterrupt("stop")
    with pytest.raises(CustomInterrupt) as exc_info:
        try:
            raise original
        except BaseException:
            friendly_traceback.session.exception_hook(*sys.exc_info())

    assert exc_info.value is original
    assert exc_info.value.args == ("stop",)


def test_explain_traceback_reraises_without_capturing():
    friendly_traceback.set_stream("capture")
    try:
        friendly_traceback.get_output()

        original_exit = SystemExit(0)
        with pytest.raises(SystemExit) as exc_info:
            try:
                raise original_exit
            except BaseException:
                friendly_traceback.explain_traceback(redirect="capture")
        assert exc_info.value is original_exit
        assert exc_info.value.code == 0
        assert friendly_traceback.get_output() == ""

        original_ki = KeyboardInterrupt()
        with pytest.raises(KeyboardInterrupt) as exc_info:
            try:
                raise original_ki
            except BaseException:
                friendly_traceback.explain_traceback(redirect="capture")
        assert exc_info.value is original_ki
        assert exc_info.value.args == ()
        assert friendly_traceback.get_output() == ""
    finally:
        friendly_traceback.set_stream(None)


def test_exception_hook_non_instance_values():
    with pytest.raises(SystemExit) as exc_info:
        friendly_traceback.session.exception_hook(SystemExit, 0, None)
    assert exc_info.value.code == 0

    with pytest.raises(SystemExit) as exc_info:
        friendly_traceback.session.exception_hook(SystemExit, 2, None)
    assert exc_info.value.code == 2

    with pytest.raises(SystemExit) as exc_info:
        friendly_traceback.session.exception_hook(SystemExit, None, None)
    assert exc_info.value.code is None

    with pytest.raises(KeyboardInterrupt) as exc_info:
        friendly_traceback.session.exception_hook(KeyboardInterrupt, None, None)
    assert exc_info.value.args == ()

    with pytest.raises(KeyboardInterrupt) as exc_info:
        friendly_traceback.session.exception_hook(KeyboardInterrupt, "stop", None)
    assert exc_info.value.args == ("stop",)


@pytest.mark.parametrize(
    ("exit_stmt", "expected_rc", "expected_stderr"),
    [
        ("sys.exit(0)", 0, ""),
        ("sys.exit(2)", 2, ""),
        ("sys.exit('error message')", 1, "error message\n"),
        ("sys.exit()", 0, ""),
    ],
)
def test_subprocess_direct_exception_hook_system_exit(
    exit_stmt, expected_rc, expected_stderr
):
    code = (
        "import sys, friendly_traceback\n"
        "try:\n"
        f"    {exit_stmt}\n"
        "except BaseException:\n"
        "    friendly_traceback.session.exception_hook(*sys.exc_info())\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == expected_rc
    assert proc.stderr == expected_stderr
    assert proc.stdout == ""


def test_subprocess_direct_exception_hook_keyboard_interrupt():
    code = (
        "import sys, friendly_traceback\n"
        "try:\n"
        "    raise KeyboardInterrupt('stop')\n"
        "except BaseException:\n"
        "    friendly_traceback.session.exception_hook(*sys.exc_info())\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0
    assert "KeyboardInterrupt: stop" in proc.stderr
    assert "During handling of the above exception" not in proc.stderr


@pytest.mark.parametrize(
    ("exit_stmt", "expected_rc", "expected_stderr"),
    [
        ("sys.exit(0)", 0, ""),
        ("sys.exit(2)", 2, ""),
        ("sys.exit('error message')", 1, "error message\n"),
        ("sys.exit()", 0, ""),
    ],
)
def test_subprocess_installed_system_exit(exit_stmt, expected_rc, expected_stderr):
    # Python normally bypasses sys.excepthook for SystemExit. Forward it as
    # an embedding application would, using the hook registered by install().
    code = (
        "import sys, friendly_traceback\n"
        "friendly_traceback.install()\n"
        "assert sys.excepthook == friendly_traceback.session.exception_hook\n"
        "try:\n"
        f"    {exit_stmt}\n"
        "except SystemExit:\n"
        "    sys.excepthook(*sys.exc_info())\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == expected_rc
    assert proc.stderr == expected_stderr
    assert proc.stdout == ""
