"""
image_processing/enhancer.py
Real OpenCV image enhancement utilities for:
- Dark-room & low-light CLAHE enhancement
- Manual brightness & contrast adjustment
- Specular lens reflection isolation
- Infrared (IR) emitter channel isolation
- Drawing bounding boxes & confidence labels onto inspection images
"""

import cv2
import numpy as np


def adjust_brightness_contrast(
    image: np.ndarray, brightness: float = 1.0, contrast: float = 1.0
) -> np.ndarray:
    """Apply linear brightness/contrast scaling safely."""
    beta = (brightness - 1.0) * 80.0
    alpha = max(0.3, min(3.0, contrast))
    return cv2.convertScaleAbs(image, alpha=alpha, beta=beta)


def enhance_low_light(image: np.ndarray) -> np.ndarray:
    """
    Enhance dark-room or low-light frames using LAB color space CLAHE
    (Contrast Limited Adaptive Histogram Equalization) + mild denoising.
    """
    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    l_chan, a_chan, b_chan = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=3.2, tileGridSize=(8, 8))
    enhanced_l = clahe.apply(l_chan)
    merged = cv2.merge((enhanced_l, a_chan, b_chan))
    enhanced = cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)
    return cv2.fastNlMeansDenoisingColored(enhanced, None, 5, 5, 7, 21)


def extract_reflection_mask(image: np.ndarray) -> np.ndarray:
    """
    Isolate sharp specular circular reflections typical of coated camera optics
    when illuminated by a smartphone flashlight or ambient light.
    """
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    # High brightness, low-to-medium saturation highlights (specular glints)
    value = hsv[:, :, 2]
    sat = hsv[:, :, 1]
    bright_mask = cv2.inRange(value, 225, 255)
    low_sat_mask = cv2.inRange(sat, 0, 95)
    combined = cv2.bitwise_and(bright_mask, low_sat_mask)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    return cv2.morphologyEx(combined, cv2.MORPH_OPEN, kernel)


def extract_infrared_mask(image: np.ndarray) -> np.ndarray:
    """
    Smartphone CMOS cameras often render 850nm/940nm IR LEDs as distinct
    purple/magenta/violet or bright white-violet blooms in dark environments.
    """
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    # Hue range ~125-170 in OpenCV (violet/magenta/purple IR glow) with high brightness
    ir_purple_mask = cv2.inRange(
        hsv, np.array([120, 45, 160]), np.array([175, 255, 255])
    )
    # Also check high-intensity R+B channel dominance over G (typical IR bleed)
    b, g, r = cv2.split(image)
    rb_avg = ((r.astype(np.int16) + b.astype(np.int16)) // 2)
    ir_bleed = ((rb_avg - g.astype(np.int16)) > 35) & (rb_avg > 170)
    bleed_mask = (ir_bleed.astype(np.uint8)) * 255

    combined = cv2.bitwise_or(ir_purple_mask, bleed_mask)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    return cv2.morphologyEx(combined, cv2.MORPH_CLOSE, kernel)


def annotate_detections(image: np.ndarray, detections: list[dict]) -> np.ndarray:
    """Draw bounding boxes and readable labels on a copy of the inspected image."""
    out = image.copy()
    for det in detections:
        bbox = det.get("bbox")
        if not bbox or len(bbox) != 4:
            continue
        x, y, w, h = [int(v) for v in bbox]
        conf = det.get("confidence", 0.0)
        label = f"{det.get('label', 'Indicator')} ({conf:.0f}%)"

        color = (0, 69, 255) if conf >= 65 else (0, 180, 255)  # Red-orange / Amber
        cv2.rectangle(out, (x, y), (x + w, y + h), color, 2)
        text_y = max(20, y - 8)
        cv2.putText(
            out,
            label,
            (x, text_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            color,
            2,
            cv2.LINE_AA,
        )
    return out
