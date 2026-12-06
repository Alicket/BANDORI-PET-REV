from PySide6.QtWidgets import QApplication

import bandori_core.global_hotkey as global_hotkey
from bandori_core.global_hotkey import (
    DEFAULT_LIVE2D_VISIBILITY_SHORTCUT,
    HOTKEY_SEQUENCE_TIMEOUT_SECONDS,
    VK_CONTROL,
    HotkeySequenceMatcher,
    normalize_hotkey_sequence,
    parse_hotkey_sequence,
)


def test_default_live2d_shortcut_is_two_step_sequence():
    steps = parse_hotkey_sequence(DEFAULT_LIVE2D_VISIBILITY_SHORTCUT)
    assert len(steps) == 2
    assert normalize_hotkey_sequence(DEFAULT_LIVE2D_VISIBILITY_SHORTCUT) == "F1, H"


def test_two_step_shortcut_triggers_once():
    matcher = HotkeySequenceMatcher(
        parse_hotkey_sequence(DEFAULT_LIVE2D_VISIBILITY_SHORTCUT)
    )

    assert not matcher.update({0x70}, now=0.0)
    assert not matcher.update(set(), now=0.1)
    assert matcher.update({0x48}, now=0.2)
    assert not matcher.update({0x48}, now=0.3)


def test_sequence_timeout_resets_progress():
    matcher = HotkeySequenceMatcher(
        parse_hotkey_sequence(DEFAULT_LIVE2D_VISIBILITY_SHORTCUT)
    )

    assert not matcher.update({0x70}, now=0.0)
    assert not matcher.update(
        {0x48},
        now=HOTKEY_SEQUENCE_TIMEOUT_SECONDS + 0.1,
    )


def test_modifier_combination_is_supported():
    matcher = HotkeySequenceMatcher(parse_hotkey_sequence("Ctrl+H"))

    assert not matcher.update({VK_CONTROL}, now=0.0)
    assert matcher.update({VK_CONTROL, 0x48}, now=0.1)


def test_empty_shortcut_can_disable_the_feature():
    assert normalize_hotkey_sequence("", allow_empty=True) == ""


def test_monitor_emits_trigger_from_polled_key_state(monkeypatch):
    app = QApplication.instance() or QApplication([])
    monitor = global_hotkey.GlobalHotkeyMonitor()
    assert monitor.set_sequence(DEFAULT_LIVE2D_VISIBILITY_SHORTCUT)
    triggered = []
    monitor.triggered.connect(lambda: triggered.append(True))

    pressed = set()

    def key_state(virtual_key):
        return -32768 if virtual_key in pressed else 0

    monkeypatch.setattr(global_hotkey, "_get_async_key_state", key_state)

    pressed.add(0x70)
    monitor._poll()
    pressed.clear()
    monitor._poll()
    pressed.add(0x48)
    monitor._poll()

    assert triggered == [True]
    assert app is not None
