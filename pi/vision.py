"""
A01: deep learning on the Raspberry Pi. Is there a mushroom in this photo?

Model: MobileNetV2, already trained on ImageNet (1000 classes), from the ONNX Model Zoo:
github.com/onnx/models, file mobilenetv2-12.onnx. We did not train it.
Eight of its classes are fungi. We add up their probabilities.
Needs: onnxruntime, pillow. Without them the rest of the gateway still works.
"""
import io
import os
import threading
import time

MODEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "mobilenetv2-12.onnx")
FUNGI = {947: "mushroom", 991: "coral fungus", 992: "agaric", 993: "gyromitra", 994: "stinkhorn",
         995: "earthstar", 996: "hen-of-the-woods", 997: "bolete"}
MIN_SCORE = 0.5                   # "mushroom" when the eight classes together reach 50 %


class MushroomDetector:
    def __init__(self):
        self._lock = threading.Lock()       # one photo at a time: the Pi has other work
        self._session = None

    def _load(self):                        # at the first photo, so the gateway starts fast
        import onnxruntime as ort
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2    # leave two of the four cores to the gateway
        self._session = ort.InferenceSession(MODEL, options, providers=["CPUExecutionProvider"])

    @staticmethod
    def _prepare(data):
        """JPEG or PNG bytes -> the input MobileNetV2 was trained on: 224 x 224, normalised."""
        import numpy as np
        from PIL import Image, ImageOps
        try:
            img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
        except Exception as e:
            raise ValueError("this file is not a photo") from e
        img = ImageOps.fit(img, (256, 256), Image.Resampling.BILINEAR).crop((16, 16, 240, 240))
        x = np.asarray(img, dtype=np.float32) / 255
        x = (x - np.array([0.485, 0.456, 0.406], np.float32)) / np.array([0.229, 0.224, 0.225], np.float32)
        return x.transpose(2, 0, 1)[None]

    def check(self, data):
        """Raises ValueError for a bad photo, ImportError when a library is missing."""
        import numpy as np
        x = self._prepare(data)
        with self._lock:
            if self._session is None:
                self._load()
            t0 = time.perf_counter()
            y = self._session.run(None, {"input": x})[0][0]
            ms = (time.perf_counter() - t0) * 1000
        p = np.exp(y - y.max())
        p /= p.sum()
        score = float(sum(p[i] for i in FUNGI))
        return {"mushroom": score >= MIN_SCORE, "score": round(score, 3), "ms": round(ms, 1),
                "closest": FUNGI[max(FUNGI, key=lambda i: p[i])]}
