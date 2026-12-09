"""Minimal Hikrobot MVS USB camera adapter for Mono8 frames."""

import sys
from ctypes import POINTER, byref, cast, memset, sizeof, string_at

import numpy as np


class MvsCamera:
    """Manage one MVS USB camera and return owned NumPy images."""

    def __init__(self, sdk_python_dir, device_index=0):
        self.sdk_python_dir = sdk_python_dir
        self.device_index = device_index
        self.model_name = ""
        self.last_error = 0

        self._mvs = None
        self._cam = None
        self._initialized = False
        self._handle_created = False
        self._opened = False
        self._grabbing = False

    @staticmethod
    def _check(ret, action):
        if ret != 0:
            code = ret & 0xFFFFFFFF
            raise RuntimeError(f"{action} failed: 0x{code:08x}")

    def _load_sdk(self):
        if self.sdk_python_dir not in sys.path:
            sys.path.insert(0, self.sdk_python_dir)

        try:
            import MvCameraControl_class as mvs
        except ImportError as exc:
            raise RuntimeError(
                f"Cannot import MVS SDK from {self.sdk_python_dir}"
            ) from exc

        return mvs

    def open(self):
        """Initialize the SDK and start continuous acquisition."""
        self._mvs = self._load_sdk()
        mvs = self._mvs

        try:
            self._check(mvs.MvCamera.MV_CC_Initialize(), "SDK initialize")
            self._initialized = True

            devices = mvs.MV_CC_DEVICE_INFO_LIST()
            self._check(
                mvs.MvCamera.MV_CC_EnumDevices(mvs.MV_USB_DEVICE, devices),
                "USB camera enumeration",
            )

            if not 0 <= self.device_index < devices.nDeviceNum:
                raise RuntimeError(
                    f"Camera index {self.device_index} unavailable; "
                    f"found {devices.nDeviceNum} USB camera(s)"
                )

            info = cast(
                devices.pDeviceInfo[self.device_index],
                POINTER(mvs.MV_CC_DEVICE_INFO),
            ).contents

            raw_model = info.SpecialInfo.stUsb3VInfo.chModelName
            self.model_name = bytes(raw_model).split(b"\0", 1)[0].decode(
                "utf-8", errors="replace"
            )

            self._cam = mvs.MvCamera()
            self._check(
                self._cam.MV_CC_CreateHandle(info), "Create camera handle"
            )
            self._handle_created = True

            self._check(
                self._cam.MV_CC_OpenDevice(mvs.MV_ACCESS_Exclusive, 0),
                "Open camera",
            )
            self._opened = True

            self._check(
                self._cam.MV_CC_SetEnumValueByString("PixelFormat", "Mono8"),
                "Set PixelFormat to Mono8",
            )
            self._check(
                self._cam.MV_CC_SetEnumValue(
                    "TriggerMode", mvs.MV_TRIGGER_MODE_OFF
                ),
                "Disable trigger mode",
            )
            self._check(self._cam.MV_CC_StartGrabbing(), "Start grabbing")
            self._grabbing = True

        except Exception:
            self.close()
            raise

    def read_frame(self, timeout_ms=1000):
        """Return an owned Mono8 array, or None with last_error set."""
        if not self._grabbing:
            raise RuntimeError("Camera is not grabbing")

        frame = self._mvs.MV_FRAME_OUT()
        memset(byref(frame), 0, sizeof(frame))

        ret = self._cam.MV_CC_GetImageBuffer(frame, timeout_ms)
        self.last_error = ret
        if ret != 0 or frame.pBufAddr is None:
            return None

        try:
            info = frame.stFrameInfo
            if info.enPixelType != self._mvs.PixelType_Gvsp_Mono8:
                raise RuntimeError(
                    f"Unexpected pixel format: 0x{info.enPixelType:08x}"
                )

            expected_size = info.nWidth * info.nHeight
            if info.nFrameLen < expected_size:
                raise RuntimeError(
                    f"Short frame: {info.nFrameLen} < {expected_size} bytes"
                )

            raw = string_at(frame.pBufAddr, info.nFrameLen)
            return np.frombuffer(
                raw, dtype=np.uint8, count=expected_size
            ).reshape(info.nHeight, info.nWidth).copy()

        finally:
            self._cam.MV_CC_FreeImageBuffer(frame)

    def close(self):
        """Release resources in reverse acquisition order."""
        if self._cam is not None:
            if self._grabbing:
                self._cam.MV_CC_StopGrabbing()
                self._grabbing = False
            if self._opened:
                self._cam.MV_CC_CloseDevice()
                self._opened = False
            if self._handle_created:
                self._cam.MV_CC_DestroyHandle()
                self._handle_created = False

        if self._initialized and self._mvs is not None:
            self._mvs.MvCamera.MV_CC_Finalize()
            self._initialized = False

        self._cam = None
