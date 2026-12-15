"""
ai_models/camera_detector.py
Genuine computer-vision and AI-assisted hidden camera detection engine.
Combines:
1. OpenCV Circular Hough Transform & Concentric Contour Analysis (pinhole & miniature lenses)
2. Specular Lens Reflection Hotspot Analysis (flashlight-assisted optics detection)
3. Infrared (IR) Emitter Pattern Analysis (850nm/940nm night-vision camera LEDs)
4. Optional YOLO (ultralytics) local object detection when weights are present
5. Optional Gemini Multimodal Vision inspection when online & API key configured

Produces deterministic, non-random detections and confidence metrics.
"""

import base64
import json
import os
import cv2
import numpy as np

from image_processing.enhancer import (
    adjust_brightness_contrast,
    annotate_detections,
    enhance_low_light,
    extract_infrared_mask,
    extract_reflection_mask,
)


class CameraDetector:
    """Multi-method hidden camera visual detector."""

    def __init__(
        self,
        gemini_api_key: str = "",
        gemini_model: str = "gemini-2.5-flash",
        yolo_model_path: str = "",
    ):
        self.gemini_api_key = gemini_api_key
        self.gemini_model = gemini_model
        self.yolo_model_path = yolo_model_path
        self._yolo = None

    def _try_load_yolo(self):
        """Load ultralytics YOLO model if installed and weight file exists."""
        if self._yolo is not None:
            return self._yolo
        if self.yolo_model_path and os.path.exists(self.yolo_model_path):
            try:
                from ultralytics import YOLO

                self._yolo = YOLO(self.yolo_model_path)
            except Exception:
                self._yolo = None
        return self._yolo

    def _preprocess(
        self,
        image: np.ndarray,
        lighting_condition: str,
        brightness: float,
        contrast: float,
    ) -> np.ndarray:
        """Apply brightness/contrast & dark-room enhancement when needed."""
        img = adjust_brightness_contrast(image, brightness=brightness, contrast=contrast)
        mean_luma = float(np.mean(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)))
        if lighting_condition in ("dark", "low_light") or mean_luma < 65.0:
            img = enhance_low_light(img)
        return img

    def _detect_circular_lenses(
        self, image: np.ndarray, sensitivity: str = "standard"
    ) -> list[dict]:
        """
        Detect small circular lens-like structures and pinhole apertures
        using HoughCircles + concentric gradient dark-center verification.
        """
        detections = []
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (5, 5), 1.2)
        h_img, w_img = gray.shape

        param2 = 24 if sensitivity == "high" else 32
        circles = cv2.HoughCircles(
            blurred,
            cv2.HOUGH_GRADIENT,
            dp=1.2,
            minDist=max(18, min(w_img, h_img) // 20),
            param1=90,
            param2=param2,
            minRadius=4,
            maxRadius=max(35, min(w_img, h_img) // 10),
        )

        if circles is None:
            return detections

        circles = np.round(circles[0, :]).astype("int")
        for (cx, cy, r) in circles[:15]:
            x1 = max(0, cx - r)
            y1 = max(0, cy - r)
            x2 = min(w_img, cx + r)
            y2 = min(h_img, cy + r)
            if x2 - x1 < 6 or y2 - y1 < 6:
                continue

            roi = gray[y1:y2, x1:x2]
            inner_r = max(2, r // 2)
            center_patch = gray[
                max(0, cy - inner_r) : min(h_img, cy + inner_r),
                max(0, cx - inner_r) : min(w_img, cx + inner_r),
            ]
            if center_patch.size == 0:
                continue

            center_mean = float(np.mean(center_patch))
            ring_mean = float(np.mean(roi))
            edge_energy = float(np.mean(cv2.Canny(roi, 60, 150)))

            # Camera lenses exhibit a dark optical core surrounded by a bezel/ring + crisp edge
            darkness_delta = ring_mean - center_mean
            if center_mean < 95.0 and darkness_delta > 6.0 and edge_energy > 12.0:
                conf = min(94.0, 52.0 + darkness_delta * 0.9 + edge_energy * 0.25)
                detections.append({
                    "label": "Potential Pinhole / Lens Aperture",
                    "method": "opencv_lens_circle",
                    "confidence": round(conf, 1),
                    "bbox": [int(x1), int(y1), int(x2 - x1), int(y2 - y1)],
                    "details": (
                        f"Circular dark-core optical structure (radius {r}px, "
                        f"center luma {center_mean:.0f}, ring contrast +{darkness_delta:.1f})."
                    ),
                })

        return detections

    def _detect_lens_reflections(
        self, image: np.ndarray, sensitivity: str = "standard"
    ) -> list[dict]:
        """
        Analyze compact, high-circularity specular reflections characteristic
        of glass camera optics reflecting flashlight or ambient light.
        """
        detections = []
        mask = extract_reflection_mask(image)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        min_area = 8 if sensitivity == "high" else 14
        max_area = 900

        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < min_area or area > max_area:
                continue
            perim = cv2.arcLength(cnt, True)
            if perim <= 0:
                continue
            circularity = (4.0 * np.pi * area) / (perim * perim)
            if circularity >= 0.62:
                x, y, w, h = cv2.boundingRect(cnt)
                conf = min(92.0, 55.0 + circularity * 35.0)
                detections.append({
                    "label": "Suspicious Lens Reflection Spot",
                    "method": "lens_reflection",
                    "confidence": round(conf, 1),
                    "bbox": [int(x), int(y), int(w), int(h)],
                    "details": (
                        f"Compact circular specular glint (area {area:.0f}px, "
                        f"circularity {circularity:.2f}) consistent with coated lens glass."
                    ),
                })

        return detections[:10]

    def _detect_infrared_emitters(self, image: np.ndarray) -> list[dict]:
        """
        Identify infrared LED clusters / purple-violet IR blooms from night-vision cameras.
        """
        detections = []
        ir_mask = extract_infrared_mask(image)
        contours, _ = cv2.findContours(
            ir_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )

        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < 10 or area > 2500:
                continue
            perim = cv2.arcLength(cnt, True)
            if perim <= 0:
                continue
            circularity = (4.0 * np.pi * area) / (perim * perim)
            if circularity >= 0.45:
                x, y, w, h = cv2.boundingRect(cnt)
                conf = min(95.0, 58.0 + circularity * 32.0)
                detections.append({
                    "label": "Potential Infrared (IR) Emitter",
                    "method": "infrared_pattern",
                    "confidence": round(conf, 1),
                    "bbox": [int(x), int(y), int(w), int(h)],
                    "details": (
                        f"Violet/IR-spectrum light hotspot (area {area:.0f}px, "
                        f"circularity {circularity:.2f}) matching night-vision IR LED signature."
                    ),
                })

        return detections[:10]

    def _detect_yolo_objects(self, image: np.ndarray) -> list[dict]:
        """Run local YOLO model if weights are installed."""
        yolo = self._try_load_yolo()
        if yolo is None:
            return []

        detections = []
        camera_related = {
            "cell phone",
            "tv",
            "laptop",
            "clock",
            "remote",
            "camera",
        }
        try:
            results = yolo.predict(image, conf=0.35, verbose=False)
            for res in results:
                for box in res.boxes:
                    cls_id = int(box.cls[0])
                    cls_name = res.names.get(cls_id, "object")
                    conf = float(box.conf[0]) * 100.0
                    if cls_name.lower() in camera_related:
                        x1, y1, x2, y2 = [int(v) for v in box.xyxy[0].tolist()]
                        detections.append({
                            "label": f"Electronic Object ({cls_name})",
                            "method": "yolo_object_detection",
                            "confidence": round(conf, 1),
                            "bbox": [x1, y1, x2 - x1, y2 - y1],
                            "details": (
                                f"YOLO detected '{cls_name}' which may house or conceal an optical lens."
                            ),
                        })
        except Exception:
            pass
        return detections

    def _analyze_with_gemini_vision(self, image: np.ndarray) -> dict | None:
        """
        Optional online Gemini Vision inspection when GEMINI_API_KEY is configured.
        Returns structured assessment of visible cameras, pinhole housings, or electronic devices.
        """
        if not self.gemini_api_key:
            return None
        try:
            from google import genai
            from google.genai import types

            ok, buf = cv2.imencode(".jpg", image, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
            if not ok:
                return None

            client = genai.Client(api_key=self.gemini_api_key)
            prompt = (
                "Inspect this room/object photo strictly for hidden cameras, pinhole lenses, "
                "wireless IP cameras, smoke-detector/clock housings with unusual holes, or IR LEDs. "
                "Respond ONLY as JSON with keys: "
                "{\"suspicious_found\": bool, \"confidence\": number_0_to_100, "
                "\"findings\": [string], \"summary\": string}."
            )
            response = client.models.generate_content(
                model=self.gemini_model,
                contents=[
                    types.Part.from_bytes(data=buf.tobytes(), mime_type="image/jpeg"),
                    prompt,
                ],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json"
                ),
            )
            return json.loads(response.text)
        except Exception as exc:
            return {"error": str(exc)}

    def analyze_image_array(
        self,
        image: np.ndarray,
        inspection_mode: str = "continuous",
        lighting_condition: str = "normal",
        brightness: float = 1.0,
        contrast: float = 1.0,
        sensitivity: str = "standard",
        use_gemini_vision: bool = False,
    ) -> dict:
        """Run the configured visual inspection pipeline on a BGR OpenCV image array."""
        processed = self._preprocess(image, lighting_condition, brightness, contrast)

        detections: list[dict] = []
        if inspection_mode in ("continuous", "image_upload", "ai_visual", "offline_scan"):
            detections.extend(self._detect_circular_lenses(processed, sensitivity))
            detections.extend(self._detect_lens_reflections(processed, sensitivity))
            detections.extend(self._detect_infrared_emitters(processed))
            detections.extend(self._detect_yolo_objects(processed))
        elif inspection_mode == "lens_reflection":
            detections.extend(self._detect_lens_reflections(processed, sensitivity))
            detections.extend(self._detect_circular_lenses(processed, sensitivity))
        elif inspection_mode == "infrared":
            detections.extend(self._detect_infrared_emitters(processed))
        else:
            detections.extend(self._detect_circular_lenses(processed, sensitivity))

        ai_notes = None
        if use_gemini_vision:
            ai_res = self._analyze_with_gemini_vision(processed)
            if ai_res and not ai_res.get("error"):
                ai_notes = ai_res.get("summary")
                if ai_res.get("suspicious_found"):
                    for item in ai_res.get("findings", []):
                        detections.append({
                            "label": "AI Visual Indicator",
                            "method": "gemini_vision",
                            "confidence": float(ai_res.get("confidence", 75.0)),
                            "bbox": [],
                            "details": str(item),
                        })
            elif ai_res and ai_res.get("error"):
                ai_notes = f"AI Vision note: {ai_res['error']}"

        h_img, w_img = processed.shape[:2]
        suspicious_count = len(detections)
        final_status = (
            "WARNING: Your inspected area may be UNSAFE. Suspicious camera indicators detected."
            if suspicious_count > 0
            else "Your inspected area appears SAFE."
        )

        summary = (
            f"Analyzed frame ({w_img}x{h_img}) via {inspection_mode} in {lighting_condition} lighting. "
            f"Detected {suspicious_count} suspicious visual indicator(s)."
        )

        return {
            "processed_image": processed,
            "width": w_img,
            "height": h_img,
            "detections": detections,
            "suspicious_count": suspicious_count,
            "final_safety_status": final_status,
            "summary": summary,
            "ai_notes": ai_notes,
        }

    def analyze_base64_frame(self, frame_b64: str, **kwargs) -> dict:
        """Decode a base64 image frame from browser WebRTC canvas and analyze it."""
        if "," in frame_b64:
            frame_b64 = frame_b64.split(",", 1)[1]
        raw = base64.b64decode(frame_b64)
        np_arr = np.frombuffer(raw, np.uint8)
        image = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        if image is None:
            return {"error": "Unable to decode camera frame.", "detections": []}

        res = self.analyze_image_array(image, **kwargs)
        res.pop("processed_image", None)
        return res

    def analyze_image_file(
        self, image_path: str, annotated_output_path: str, **kwargs
    ) -> dict:
        """Analyze an image file from disk and write an annotated copy."""
        image = cv2.imread(image_path)
        if image is None:
            return {
                "error": "Could not read uploaded image file.",
                "detections": [],
                "suspicious_count": 0,
                "final_safety_status": "Your inspected area appears SAFE.",
            }

        res = self.analyze_image_array(image, **kwargs)
        processed = res.pop("processed_image")
        annotated = annotate_detections(processed, res["detections"])
        cv2.imwrite(annotated_output_path, annotated)
        return res
