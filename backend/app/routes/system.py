"""系统工具路由：数据目录查询 + 系统目录选择窗口（Windows 原生 IFileOpenDialog）。"""

from __future__ import annotations

import asyncio
import ctypes
from ctypes import wintypes

from fastapi import APIRouter

from backend.infra.storage import default_data_dir

router = APIRouter(prefix="/api/system", tags=["system"])


@router.get("/paths")
def get_paths() -> dict:
    """返回应用数据目录与 agents 目录的真实绝对路径（供前端工作空间展示）。"""
    data_dir = default_data_dir()
    return {"data_dir": str(data_dir), "agents_dir": str(data_dir / "agents")}


# ---- COM 类型定义（IFileOpenDialog 目录选择） ----

class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_ulong),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", ctypes.c_ubyte * 8),
    ]


def _guid(text: str) -> _GUID:
    """解析 `{xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx}` 格式的 GUID。"""
    s = text.strip("{}")
    a, b, c, d, e = s.split("-")
    data4 = bytes.fromhex(d + e)
    return _GUID(int(a, 16), int(b, 16), int(c, 16), (ctypes.c_ubyte * 8)(*data4))


class _IFileOpenDialogVtbl(ctypes.Structure):
    """IFileOpenDialog 虚表（IUnknown + IModalWindow + IFileDialog + IFileOpenDialog）。"""

    _fields_ = [
        ("QueryInterface", ctypes.c_void_p),
        ("AddRef", ctypes.c_void_p),
        ("Release", ctypes.c_void_p),
        ("Show", ctypes.c_void_p),
        ("SetFileTypes", ctypes.c_void_p),
        ("SetFileTypeIndex", ctypes.c_void_p),
        ("GetFileTypeIndex", ctypes.c_void_p),
        ("Advise", ctypes.c_void_p),
        ("Unadvise", ctypes.c_void_p),
        ("SetOptions", ctypes.c_void_p),
        ("GetOptions", ctypes.c_void_p),
        ("SetDefaultFolder", ctypes.c_void_p),
        ("SetFolder", ctypes.c_void_p),
        ("GetFolder", ctypes.c_void_p),
        ("GetCurrentSelection", ctypes.c_void_p),
        ("SetFileName", ctypes.c_void_p),
        ("GetFileName", ctypes.c_void_p),
        ("SetTitle", ctypes.c_void_p),
        ("SetOkButtonLabel", ctypes.c_void_p),
        ("SetFileNameLabel", ctypes.c_void_p),
        ("GetResult", ctypes.c_void_p),
        ("AddPlace", ctypes.c_void_p),
        ("SetDefaultExtension", ctypes.c_void_p),
        ("Close", ctypes.c_void_p),
        ("SetClientGuid", ctypes.c_void_p),
        ("ClearClientData", ctypes.c_void_p),
        ("SetFilter", ctypes.c_void_p),
        ("GetResults", ctypes.c_void_p),
        ("GetSelectedItems", ctypes.c_void_p),
    ]


class _IFileOpenDialog(ctypes.Structure):
    _fields_ = [("lpVtbl", ctypes.POINTER(_IFileOpenDialogVtbl))]


class _IShellItemVtbl(ctypes.Structure):
    """IShellItem 虚表（只需 GetDisplayName / Release）。"""

    _fields_ = [
        ("QueryInterface", ctypes.c_void_p),
        ("AddRef", ctypes.c_void_p),
        ("Release", ctypes.c_void_p),
        ("BindToHandler", ctypes.c_void_p),
        ("GetParent", ctypes.c_void_p),
        ("GetDisplayName", ctypes.c_void_p),
        ("GetAttributes", ctypes.c_void_p),
        ("Compare", ctypes.c_void_p),
    ]


class _IShellItem(ctypes.Structure):
    _fields_ = [("lpVtbl", ctypes.POINTER(_IShellItemVtbl))]


_HRESULT = ctypes.c_long
_SIGDN_FILESYSPATH = 0x80058000
_FOS_PICKFOLDERS = 0x00000020
_FOS_FORCEFILESYSTEM = 0x00000040
_S_OK = 0
_CLSCTX_INPROC_SERVER = 1
_CLSID_FileOpenDialog = "{DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7}"
_IID_IFileOpenDialog = "{D57C7288-D4AD-4768-BE02-9D969532D960}"

_Show = ctypes.WINFUNCTYPE(_HRESULT, ctypes.POINTER(_IFileOpenDialog), wintypes.HWND)
_SetOptions = ctypes.WINFUNCTYPE(_HRESULT, ctypes.POINTER(_IFileOpenDialog), wintypes.DWORD)
_SetTitle = ctypes.WINFUNCTYPE(_HRESULT, ctypes.POINTER(_IFileOpenDialog), wintypes.LPCWSTR)
_GetResult = ctypes.WINFUNCTYPE(_HRESULT, ctypes.POINTER(_IFileOpenDialog), ctypes.POINTER(ctypes.POINTER(_IShellItem)))
_Release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)
_GetDisplayName = ctypes.WINFUNCTYPE(_HRESULT, ctypes.POINTER(_IShellItem), ctypes.c_ulong, ctypes.POINTER(wintypes.LPWSTR))


def _ask_directory() -> str:
    """弹出 Windows 原生目录选择框（IFileOpenDialog），返回选中路径；取消返回空串。"""
    ole32 = ctypes.windll.ole32
    ole32.CoCreateInstance.restype = _HRESULT
    ole32.CoCreateInstance.argtypes = [
        ctypes.POINTER(_GUID), ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p),
    ]
    ole32.CoTaskMemFree.restype = None
    ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]

    ole32.CoInitialize(None)
    try:
        pfd = ctypes.c_void_p()
        hr = ole32.CoCreateInstance(
            ctypes.byref(_guid(_CLSID_FileOpenDialog)), None, _CLSCTX_INPROC_SERVER,
            ctypes.byref(_guid(_IID_IFileOpenDialog)), ctypes.byref(pfd),
        )
        if hr != _S_OK or not pfd:
            return ""
        pfd_ptr = ctypes.cast(pfd, ctypes.POINTER(_IFileOpenDialog))
        vtbl = pfd_ptr.contents.lpVtbl.contents

        _SetOptions(vtbl.SetOptions)(pfd_ptr, _FOS_PICKFOLDERS | _FOS_FORCEFILESYSTEM)
        _SetTitle(vtbl.SetTitle)(pfd_ptr, "选择目录")

        hr = _Show(vtbl.Show)(pfd_ptr, None)
        if hr != _S_OK:  # 用户取消（S_FALSE）或出错
            _Release(vtbl.Release)(pfd_ptr)
            return ""

        psi = ctypes.POINTER(_IShellItem)()
        _GetResult(vtbl.GetResult)(pfd_ptr, ctypes.byref(psi))
        result = ""
        if psi:
            psi_vtbl = psi.contents.lpVtbl.contents
            psz = wintypes.LPWSTR()
            _GetDisplayName(psi_vtbl.GetDisplayName)(psi, _SIGDN_FILESYSPATH, ctypes.byref(psz))
            if psz:
                result = psz.value
                ole32.CoTaskMemFree(psz)
            _Release(psi_vtbl.Release)(psi)
        _Release(vtbl.Release)(pfd_ptr)
        return result
    finally:
        ole32.CoUninitialize()


@router.post("/select-directory")
async def select_directory() -> dict:
    """弹出系统目录选择框，返回用户选中的目录路径（独立线程执行，不阻塞事件循环）。"""
    path = await asyncio.to_thread(_ask_directory)
    return {"path": path}
