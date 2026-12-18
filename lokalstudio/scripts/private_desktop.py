"""Run one executable on a new Windows desktop without activating it."""
import ctypes
from ctypes import wintypes
import subprocess
import sys
import uuid


class StartupInfo(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD), ("reserved", wintypes.LPWSTR),
        ("desktop", wintypes.LPWSTR), ("title", wintypes.LPWSTR),
        *[(n, wintypes.DWORD) for n in ("x", "y", "width", "height", "cols", "rows", "fill", "flags")],
        ("show", wintypes.WORD), ("reserved_size", wintypes.WORD),
        ("reserved_data", ctypes.c_void_p),
        *[(n, wintypes.HANDLE) for n in ("stdin", "stdout", "stderr")],
    ]


class ProcessInfo(ctypes.Structure):
    _fields_ = [("process", wintypes.HANDLE), ("thread", wintypes.HANDLE),
                ("pid", wintypes.DWORD), ("tid", wintypes.DWORD)]


def run(executable, arguments, directory):
    """Never switch to the desktop. If its creation fails, never start the application."""
    if sys.platform != "win32":
        raise OSError("This workflow needs the private desktop of Windows.")
    user = ctypes.WinDLL("user32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create_desktop = user.CreateDesktopW
    create_desktop.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p,
                               wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
    create_desktop.restype = wintypes.HANDLE
    user.CloseDesktop.argtypes = [wintypes.HANDLE]
    create_process = kernel.CreateProcessW
    create_process.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_void_p,
                               ctypes.c_void_p, wintypes.BOOL, wintypes.DWORD, ctypes.c_void_p,
                               wintypes.LPCWSTR, ctypes.POINTER(StartupInfo), ctypes.POINTER(ProcessInfo)]
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    name = "Lokalstudio-" + uuid.uuid4().hex
    desktop = create_desktop(name, None, None, 0, 0x01FF, None)
    if not desktop:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        # Fail before process creation if the new desktop cannot be distinguished
        # from the one receiving the user's input.
        user.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        user.OpenInputDesktop.restype = wintypes.HANDLE
        user.GetUserObjectInformationW.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                                  wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
        active = user.OpenInputDesktop(0, False, 1)
        if not active:
            raise ctypes.WinError(ctypes.get_last_error())
        def desktop_name(handle):
            buffer = ctypes.create_unicode_buffer(256)
            size = wintypes.DWORD()
            if not user.GetUserObjectInformationW(handle, 2, buffer, ctypes.sizeof(buffer), ctypes.byref(size)):
                raise ctypes.WinError(ctypes.get_last_error())
            return buffer.value
        try:
            if desktop_name(desktop) != name or desktop_name(active).casefold() == name.casefold():
                raise RuntimeError("Could not verify a non-displayed desktop.")
        finally:
            user.CloseDesktop(active)
        start = StartupInfo(cb=ctypes.sizeof(StartupInfo), desktop=name, flags=1, show=0)
        proc = ProcessInfo()
        cmd = [str(executable), *map(str, arguments)]
        line = ctypes.create_unicode_buffer(subprocess.list2cmdline(cmd))
        if not create_process(str(executable), line, None, None, False, 0x08000000, None,
                              str(directory), ctypes.byref(start), ctypes.byref(proc)):
            raise ctypes.WinError(ctypes.get_last_error())
        kernel.CloseHandle(proc.thread)
        try:
            print(f"{executable.name} PID {proc.pid}", flush=True)
            if kernel.WaitForSingleObject(proc.process, 0xFFFFFFFF) != 0:
                raise ctypes.WinError(ctypes.get_last_error())
            code = wintypes.DWORD()
            if not kernel.GetExitCodeProcess(proc.process, ctypes.byref(code)):
                raise ctypes.WinError(ctypes.get_last_error())
            return code.value
        finally:
            kernel.CloseHandle(proc.process)
    finally:
        user.CloseDesktop(desktop)
