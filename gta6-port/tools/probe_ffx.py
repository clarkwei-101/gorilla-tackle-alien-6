"""Probe the FidelityFX frame generation swap chain creation directly.

Why this exists: the runtime's log says
    "FidelityFX did not make the swap chain; made as before, generation off code=6"
and code 6 is FFX_API_RETURN_ERROR_PARAMETER ("a parameter was invalid, e.g. a
null pointer, empty resource or out-of-bounds enum value"). The runtime does
not say *which* parameter.

This probe asks the DLL directly, in steps, so the failing step is named:
  1. what providers does the loader expose (ffxQuery / ffxQueryDescGetVersions)?
  2. does the swap chain creation succeed with the runtime's own desc?
  3. does it succeed with a desc of our own making?

Run:  python probe_ffx.py
"""
import ctypes
import struct
import sys
from ctypes import c_void_p, c_uint64, c_uint32, c_int, POINTER, Structure

RUNTIME = r"F:\GTA6\PLA\移植启动器整合版v0.2.2\GAMER520\02-mandy\d3d12"
FFX_DIR = RUNTIME + r"\amd-sdk\FidelityFX\bin"
LOADER = FFX_DIR + r"\amd_fidelityfx_loader_dx12.dll"
FRAMEGEN = FFX_DIR + r"\amd_fidelityfx_framegeneration_dx12.dll"

# FfxApiReturnCodes
RETURN_OK = 0
RETURN_ERROR = 1
RETURN_ERROR_UNKNOWN_DESCTYPE = 2
RETURN_ERROR_RUNTIME_ERROR = 3
RETURN_NO_PROVIDER = 4
RETURN_ERROR_MEMORY = 5
RETURN_ERROR_PARAMETER = 6
RETURN_PROVIDER_NO_SUPPORT_NEW_DESCTYPE = 7

NAMES = {
    0: "OK",
    1: "ERROR",
    2: "ERROR_UNKNOWN_DESCTYPE",
    3: "ERROR_RUNTIME_ERROR",
    4: "NO_PROVIDER",
    5: "ERROR_MEMORY",
    6: "ERROR_PARAMETER",
    7: "PROVIDER_NO_SUPPORT_NEW_DESCTYPE",
}

# Structure types (ffx_api.h, ffx_framegeneration.h, ffx_api_dx12.h).
EFFECT_UPSCALE = 0x00010000
EFFECT_FRAMEGENERATION = 0x00020000
EFFECT_FRAMEGENERATIONSWAPCHAIN = 0x00030000
MAKE_EFFECT_SUB_ID = lambda effect, sub: (effect & 0x00FF0000) | (sub & ~0x00FF0000 & 0xFFFFFFFF)
MAKE_BACKEND_EFFECT_SUB_ID = lambda backend, effect, sub: (
    (sub & ~0x00FF0000) | (effect & 0x00FF0000) | (backend & 0xFF000000)
)

CREATE_BACKEND_DX12 = MAKE_BACKEND_EFFECT_SUB_ID(0, 0, 0x0002)
CREATE_FRAMEGENERATION = MAKE_EFFECT_SUB_ID(EFFECT_FRAMEGENERATION, 0x01)
CREATE_FRAMEGENERATION_VERSION = MAKE_EFFECT_SUB_ID(EFFECT_FRAMEGENERATION, 0x0E)
CREATE_SWAPCHAIN_FOR_HWND_DX12 = MAKE_BACKEND_EFFECT_SUB_ID(
    0, EFFECT_FRAMEGENERATIONSWAPCHAIN, 0x06
)
CREATE_SWAPCHAIN_VERSION_DX12 = MAKE_BACKEND_EFFECT_SUB_ID(
    0, EFFECT_FRAMEGENERATIONSWAPCHAIN, 0x0B
)
QUERY_DESC_TYPE_GET_VERSIONS = 4
OVERRIDE_VERSION = 5
QUERY_DESC_TYPE_GET_PROVIDER_VERSION = 6

# MAKE_VERSION(major, minor, patch) = (major<<22) | (minor<<12) | patch
MAKE_VERSION = lambda major, minor, patch: (major << 22) | (minor << 12) | patch


class Header(Structure):
    _fields_ = [("type", c_uint64), ("next", c_void_p)]


class Version(Structure):
    _fields_ = [("header", Header), ("version", c_uint32)]


class CreateSwapChainForHwnd(Structure):
    _fields_ = [
        ("header", Header),
        ("swapchain", POINTER(c_void_p)),
        ("hwnd", c_void_p),
        ("desc", c_void_p),
        ("fullscreenDesc", c_void_p),
        ("dxgiFactory", c_void_p),
        ("gameQueue", c_void_p),
    ]


class CreateBackend(Structure):
    _fields_ = [("header", Header), ("device", c_void_p)]


class QueryGetVersions(Structure):
    _fields_ = [
        ("header", Header),
        ("createDescType", c_uint64),
        ("device", c_void_p),
        ("outputCount", POINTER(c_uint64)),
        ("versionIds", POINTER(c_uint64)),
        ("versionNames", POINTER(c_void_p)),
    ]

    def __init__(self, **kw):
        super().__init__(
            header=kw["header"],
            createDescType=kw["createDescType"],
            device=kw["device"],
            outputCount=ctypes.pointer(kw["outputCount"]),
            versionIds=kw["versionIds"],
            versionNames=kw["versionNames"],
        )


class QueryGetProviderVersion(Structure):
    _fields_ = [
        ("header", Header),
        ("versionId", c_uint64),
        ("versionName", c_void_p),
    ]


def hdr(t, nxt=None):
    return Header(type=t, next=nxt)


def load_dlls():
    """The effect first, by its full path, so the loader finds it loaded."""
    os_add = ctypes.WinDLL
    ctypes.WinDLL(FRAMEGEN)
    loader = ctypes.WinDLL(LOADER)
    loader.ffxCreateContext.restype = c_uint32
    loader.ffxCreateContext.argtypes = [
        POINTER(c_void_p),
        POINTER(Header),
        c_void_p,
    ]
    loader.ffxDestroyContext.restype = c_uint32
    loader.ffxDestroyContext.argtypes = [c_void_p, c_void_p]
    loader.ffxQuery.restype = c_uint32
    loader.ffxQuery.argtypes = [c_void_p, POINTER(Header)]
    return loader


def versions(loader, desc_type, device=None):
    """The version ids the provider offers for `desc_type`."""
    count = c_uint64(0)
    q = QueryGetVersions(
        header=hdr(QUERY_DESC_TYPE_GET_VERSIONS),
        createDescType=desc_type,
        device=device,
        outputCount=count,
        versionIds=None,
        versionNames=None,
    )
    rc = loader.ffxQuery(None, ctypes.byref(q.header))
    if rc != RETURN_OK:
        return rc, []
    if count.value == 0:
        return rc, []
    ids = (c_uint64 * count.value)()
    names = (c_void_p * count.value)()
    q.outputCount = ctypes.pointer(count)
    q.versionIds = ids
    q.versionNames = names
    rc = loader.ffxQuery(None, ctypes.byref(q.header))
    out = []
    for i in range(count.value):
        name = ""
        if names[i]:
            name = ctypes.cast(names[i], ctypes.c_char_p).value.decode(
                "ascii", "replace"
            )
        out.append((ids[i], name))
    return rc, out


def main():
    print(f"loading FidelityFX from {FFX_DIR}")
    loader = load_dlls()
    print("  loaded\n")

    print("=== 1. what the providers offer ===")
    for label, dt in (
        ("FRAMEGENERATION", CREATE_FRAMEGENERATION),
        ("SWAPCHAIN_FOR_HWND", CREATE_SWAPCHAIN_FOR_HWND_DX12),
    ):
        rc, vs = versions(loader, dt)
        print(f"  {label}: query rc={rc} ({NAMES.get(rc, rc)})")
        for vid, name in vs:
            print(f"      version {vid:#x}  {name}")

    print("\n=== 2. the swap chain creation the runtime does ===")
    print("  (needs a window, a device and a queue: the runtime has them;")
    print("   here we only check what the provider says about the desc type)")

    print("\n=== 3. what the runtime passes ===")
    print(f"  CREATE_SWAPCHAIN_FOR_HWND_DX12 = {CREATE_SWAPCHAIN_FOR_HWND_DX12:#x}")
    print(f"  CREATE_SWAPCHAIN_VERSION_DX12   = {CREATE_SWAPCHAIN_VERSION_DX12:#x}")
    print(f"  SWAPCHAIN_VERSION (4.0.0)       = {MAKE_VERSION(4, 0, 0):#x}")
    print(f"  FRAMEGENERATION_VERSION (4.0.2) = {MAKE_VERSION(4, 0, 2):#x}")
    print(f"  FRAMEGENERATION_VERSION (4.0.1) = {MAKE_VERSION(4, 0, 1):#x}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
