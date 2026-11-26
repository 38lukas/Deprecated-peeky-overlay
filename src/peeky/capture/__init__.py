"""PresentMon: start the process, parse its CSV output, choose the target process (M2).

- ``parser``: CSV lines → ``PresentRow`` by column name, with aliases (M2.3)
- ``presentmon``: PresentMon child process and reader thread (M2.5)
- ``target``: pure rules for target process and swap chain (M2.6)
- ``router``: puts the target's frames into the ring buffer, thread-safe (M2.6)
- ``session``: ``FrameCapture`` ties PresentMon, foreground watcher and router together
"""

from peeky.capture.parser import CsvLayout, HeaderError, PresentRow
from peeky.capture.presentmon import PresentMonProcess
from peeky.capture.router import CaptureStatus, FrameRouter
from peeky.capture.session import FrameCapture
from peeky.capture.target import SwapChainPicker, Target, TargetSelector, is_playable

__all__ = [
    "CaptureStatus",
    "CsvLayout",
    "FrameCapture",
    "FrameRouter",
    "HeaderError",
    "PresentMonProcess",
    "PresentRow",
    "SwapChainPicker",
    "Target",
    "TargetSelector",
    "is_playable",
]
