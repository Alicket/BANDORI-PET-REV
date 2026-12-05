from typing import Any

LIVE2D_SCALE_MIN = 25
LIVE2D_SCALE_MAX = 500
LIVE2D_MOC3_BASE_HEIGHT = 800
LIVE2D_MOC3_VISIBLE_HEIGHT_MIN = 500
LIVE2D_MOC3_VISIBLE_HEIGHT_MAX = LIVE2D_MOC3_BASE_HEIGHT
LIVE2D_MOC3_RENDER_SCALE = 1.45
LIVE2D_GAZE_SMOOTHING_MIN_MS = 0
LIVE2D_GAZE_SMOOTHING_MAX_MS = 500
LIVE2D_GAZE_SMOOTHING_DEFAULT_MS = 120
LIVE2D_GAZE_VERTICAL_CORRECTION_MIN_PERCENT = 0
LIVE2D_GAZE_VERTICAL_CORRECTION_MAX_PERCENT = 50
LIVE2D_GAZE_VERTICAL_CORRECTION_DEFAULT_PERCENT = 15

LIVE2D_QUALITY_PROFILES = {
    "performance": {
        "texture_scale": 0.5,
        "use_mipmap": False,
        "bleed_passes": 0,
    },
    "balanced": {
        "texture_scale": 1.0,
        "use_mipmap": True,
        "bleed_passes": 1,
    },
}


def normalize_live2d_quality(profile: str) -> str:
    return profile if profile in LIVE2D_QUALITY_PROFILES else "balanced"


def clamp_moc3_visible_height(value: Any, default: int = LIVE2D_MOC3_VISIBLE_HEIGHT_MIN) -> int:
    try:
        height = int(round(float(value)))
    except (TypeError, ValueError, OverflowError):
        height = default
    return max(LIVE2D_MOC3_VISIBLE_HEIGHT_MIN, min(LIVE2D_MOC3_VISIBLE_HEIGHT_MAX, height))


def clamp_live2d_scale(value: Any, default: int = 100) -> int:
    """Resolve model zoom independently of the renderer's DPI conversion."""
    try:
        pct = int(round(float(value)))
    except (TypeError, ValueError, OverflowError):
        pct = default
    if pct <= 0:
        # Older configs stored 0 for automatic scaling. DPI is applied once by
        # the native window layout, so the model zoom still defaults to 100%.
        pct = default
    return max(LIVE2D_SCALE_MIN, min(LIVE2D_SCALE_MAX, pct))


def clamp_live2d_gaze_smoothing_ms(
    value: Any,
    default: int = LIVE2D_GAZE_SMOOTHING_DEFAULT_MS,
) -> int:
    """Clamp the additional gaze transition damping time."""
    try:
        milliseconds = int(round(float(value)))
    except (TypeError, ValueError, OverflowError):
        milliseconds = default
    return max(
        LIVE2D_GAZE_SMOOTHING_MIN_MS,
        min(LIVE2D_GAZE_SMOOTHING_MAX_MS, milliseconds),
    )


def clamp_live2d_gaze_vertical_correction_percent(
    value: Any,
    default: int = LIVE2D_GAZE_VERTICAL_CORRECTION_DEFAULT_PERCENT,
) -> int:
    """Clamp the nonlinear correction applied to positive vertical gaze."""
    try:
        percent = int(round(float(value)))
    except (TypeError, ValueError, OverflowError):
        percent = default
    return max(
        LIVE2D_GAZE_VERTICAL_CORRECTION_MIN_PERCENT,
        min(LIVE2D_GAZE_VERTICAL_CORRECTION_MAX_PERCENT, percent),
    )
