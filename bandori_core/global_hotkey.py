"""Global keyboard-sequence monitoring for application actions."""

from __future__ import annotations

import ctypes
import os
import time
from dataclasses import dataclass

from PySide6.QtCore import QObject, QTimer, Qt, Signal
from PySide6.QtGui import QKeySequence

DEFAULT_LIVE2D_VISIBILITY_SHORTCUT = "F1, H"
MAX_HOTKEY_STEPS = 2
HOTKEY_SEQUENCE_TIMEOUT_SECONDS = 1.5
POLL_INTERVAL_MS = 20

VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12
VK_LWIN = 0x5B
VK_RWIN = 0x5C
_MODIFIER_VKS = frozenset({VK_SHIFT, VK_CONTROL, VK_MENU, VK_LWIN, VK_RWIN})

if os.name == "nt":
    _user32 = ctypes.windll.user32
    _get_async_key_state = _user32.GetAsyncKeyState
    _get_async_key_state.argtypes = [ctypes.c_int]
    _get_async_key_state.restype = ctypes.c_short
else:
    _get_async_key_state = None


@dataclass(frozen=True)
class HotkeyStep:
    key: int
    control: bool = False
    alt: bool = False
    shift: bool = False
    meta: bool = False

    @property
    def virtual_keys(self) -> frozenset[int]:
        keys = {self.key}
        if self.control:
            keys.add(VK_CONTROL)
        if self.alt:
            keys.add(VK_MENU)
        if self.shift:
            keys.add(VK_SHIFT)
        if self.meta:
            keys.update((VK_LWIN, VK_RWIN))
        return frozenset(keys)

    def modifiers_match(self, pressed: set[int]) -> bool:
        return (
            (not self.control or VK_CONTROL in pressed)
            and (not self.alt or VK_MENU in pressed)
            and (not self.shift or VK_SHIFT in pressed)
            and (
                not self.meta
                or VK_LWIN in pressed
                or VK_RWIN in pressed
            )
        )


def _virtual_key_for_qt_key(key: int) -> int | None:
    if int(Qt.Key.Key_F1) <= key <= int(Qt.Key.Key_F24):
        return 0x70 + key - int(Qt.Key.Key_F1)
    if int(Qt.Key.Key_A) <= key <= int(Qt.Key.Key_Z):
        return key
    if int(Qt.Key.Key_0) <= key <= int(Qt.Key.Key_9):
        return key
    special = {
        int(Qt.Key.Key_Backspace): 0x08,
        int(Qt.Key.Key_Tab): 0x09,
        int(Qt.Key.Key_Return): 0x0D,
        int(Qt.Key.Key_Enter): 0x0D,
        int(Qt.Key.Key_Escape): 0x1B,
        int(Qt.Key.Key_Space): 0x20,
        int(Qt.Key.Key_PageUp): 0x21,
        int(Qt.Key.Key_PageDown): 0x22,
        int(Qt.Key.Key_End): 0x23,
        int(Qt.Key.Key_Home): 0x24,
        int(Qt.Key.Key_Left): 0x25,
        int(Qt.Key.Key_Up): 0x26,
        int(Qt.Key.Key_Right): 0x27,
        int(Qt.Key.Key_Down): 0x28,
        int(Qt.Key.Key_Insert): 0x2D,
        int(Qt.Key.Key_Delete): 0x2E,
        int(Qt.Key.Key_Pause): 0x13,
        int(Qt.Key.Key_CapsLock): 0x14,
        int(Qt.Key.Key_Minus): 0xBD,
        int(Qt.Key.Key_Equal): 0xBB,
        int(Qt.Key.Key_BracketLeft): 0xDB,
        int(Qt.Key.Key_BracketRight): 0xDD,
        int(Qt.Key.Key_Backslash): 0xDC,
        int(Qt.Key.Key_Semicolon): 0xBA,
        int(Qt.Key.Key_Apostrophe): 0xDE,
        int(Qt.Key.Key_Comma): 0xBC,
        int(Qt.Key.Key_Period): 0xBE,
        int(Qt.Key.Key_Slash): 0xBF,
        int(Qt.Key.Key_QuoteLeft): 0xC0,
    }
    return special.get(key)


def parse_hotkey_sequence(value: str) -> tuple[HotkeyStep, ...]:
    sequence = QKeySequence.fromString(
        str(value or "").strip(),
        QKeySequence.SequenceFormat.PortableText,
    )
    if sequence.isEmpty() or sequence.count() > MAX_HOTKEY_STEPS:
        raise ValueError("快捷键必须是一到两个有效按键")
    steps = []
    for index in range(sequence.count()):
        combination = sequence[index]
        virtual_key = _virtual_key_for_qt_key(int(combination.key()))
        if virtual_key is None:
            raise ValueError("快捷键包含不支持的按键")
        modifiers = combination.keyboardModifiers()
        steps.append(HotkeyStep(
            key=virtual_key,
            control=bool(modifiers & Qt.KeyboardModifier.ControlModifier),
            alt=bool(modifiers & Qt.KeyboardModifier.AltModifier),
            shift=bool(modifiers & Qt.KeyboardModifier.ShiftModifier),
            meta=bool(modifiers & Qt.KeyboardModifier.MetaModifier),
        ))
    return tuple(steps)


def normalize_hotkey_sequence(value: str, *, allow_empty: bool = False) -> str:
    if not str(value or "").strip():
        if allow_empty:
            return ""
        raise ValueError("快捷键不能为空")
    sequence = QKeySequence.fromString(
        str(value or "").strip(),
        QKeySequence.SequenceFormat.PortableText,
    )
    parse_hotkey_sequence(str(value or ""))
    return sequence.toString(QKeySequence.SequenceFormat.PortableText)


class HotkeySequenceMatcher:
    """Match one- or two-step key sequences from globally polled key states."""

    def __init__(
        self,
        steps: tuple[HotkeyStep, ...],
        timeout_seconds: float = HOTKEY_SEQUENCE_TIMEOUT_SECONDS,
    ):
        self.steps = steps
        self.timeout_seconds = float(timeout_seconds)
        self._pressed: set[int] = set()
        self._step_index = 0
        self._started_at = 0.0

    def reset(self) -> None:
        self._pressed.clear()
        self._clear_progress()

    def _clear_progress(self) -> None:
        self._step_index = 0
        self._started_at = 0.0

    def update(self, pressed: set[int], now: float | None = None) -> bool:
        current_time = time.monotonic() if now is None else float(now)
        pressed = set(pressed)
        if (
            self._step_index
            and current_time - self._started_at > self.timeout_seconds
        ):
            self._clear_progress()
        newly_pressed = pressed - self._pressed
        self._pressed = pressed
        if not newly_pressed or not self.steps:
            return False

        ordered_keys = sorted(
            newly_pressed,
            key=lambda key: (
                1 if key not in {step.key for step in self.steps} else 0,
                0 if key == self.steps[0].key else 1,
                key,
            ),
        )
        for virtual_key in ordered_keys:
            if virtual_key in _MODIFIER_VKS:
                continue
            first = self.steps[0]
            if (
                self._step_index == 0
                and virtual_key == first.key
                and first.modifiers_match(pressed)
            ):
                self._step_index = 1
                self._started_at = current_time
                if self._step_index == len(self.steps):
                    self._clear_progress()
                    return True
                continue
            if self._step_index < len(self.steps):
                expected = self.steps[self._step_index]
                if (
                    virtual_key == expected.key
                    and expected.modifiers_match(pressed)
                ):
                    self._step_index += 1
                    if self._step_index == len(self.steps):
                        self._clear_progress()
                        return True
                    self._started_at = current_time
                    continue
            self._step_index = 0
            self._started_at = 0.0
        return False


class GlobalHotkeyMonitor(QObject):
    triggered = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._matcher: HotkeySequenceMatcher | None = None
        self._tracked_keys: set[int] = set()
        self._sequence = ""
        self._running = False
        self._timer = QTimer(self)
        self._timer.setInterval(POLL_INTERVAL_MS)
        self._timer.timeout.connect(self._poll)

    @property
    def sequence(self) -> str:
        return self._sequence

    @property
    def supported(self) -> bool:
        return os.name == "nt" and _get_async_key_state is not None

    def set_sequence(self, value: str) -> bool:
        try:
            sequence = normalize_hotkey_sequence(value, allow_empty=True)
            if not sequence:
                self._sequence = ""
                self._matcher = None
                self._tracked_keys.clear()
                self._timer.stop()
                return True
            steps = parse_hotkey_sequence(sequence)
        except (TypeError, ValueError):
            self._sequence = ""
            self._matcher = None
            self._tracked_keys.clear()
            self._timer.stop()
            return False
        self._sequence = sequence
        self._matcher = HotkeySequenceMatcher(steps)
        self._tracked_keys = set().union(
            *(step.virtual_keys for step in steps)
        )
        if self._running:
            self._timer.start()
        return True

    def start(self) -> None:
        self._running = True
        if self.supported and self._matcher is not None:
            self._timer.start()

    def stop(self) -> None:
        self._running = False
        self._timer.stop()

    def _poll(self) -> None:
        if self._matcher is None or _get_async_key_state is None:
            return
        pressed = {
            key
            for key in self._tracked_keys
            if _get_async_key_state(key) & 0x8000
        }
        if self._matcher.update(pressed):
            self.triggered.emit()
