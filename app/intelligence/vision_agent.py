import base64
import io
import os
import time
from typing import Any, Dict, List, Optional, Tuple

import requests
from PIL import Image


DEFAULT_OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
PREFERRED_VISION_MODELS: Tuple[str, ...] = (
    "moondream",
    "qwen2.5vl:3b",
    "gemma3:4b",
    "llava-phi3",
    "llava",
)


class MockVisionAgent:
    """Simulated vision agent for concurrency/pipeline testing only.

    Does NOT inspect image pixels or perform real visual understanding.
    """

    backend_name = "mock"
    model_name = "simulated-delay"
    is_mock = True

    def __init__(self, delay: float = 2.0) -> None:
        self.delay = max(0.0, float(delay))

    def analyze(self, image: Optional[Image.Image], instruction: str) -> Dict[str, Any]:
        start_time = time.perf_counter()
        print("Mock AI is analyzing the request.... (simulated, no visual understanding)")
        if self.delay > 0:
            time.sleep(self.delay)

        response = {
            "instruction": instruction,
            "image_received": image is not None,
            "decision": (
                "Mock analysis completed (simulated delay only; "
                "no actual visual understanding performed)."
            ),
            "is_mock": True,
        }
        inference_time = time.perf_counter() - start_time

        return {
            "response": response,
            "inference_time": inference_time,
            "backend": self.backend_name,
            "model": self.model_name,
            "is_mock": True,
        }


class OllamaVisionAgent:
    """Optional local vision-language model backend powered by Ollama.

    Designed for constrained GPUs (e.g. RTX 3050 4 GB VRAM) using small local
    models such as ``moondream`` (~1.8B) with image resizing to limit KV cache
    and latency. Requires no paid APIs or external cloud services.
    """

    backend_name = "ollama"
    is_mock = False

    def __init__(
        self,
        model: str = "moondream",
        host: str = DEFAULT_OLLAMA_HOST,
        max_image_size: int = 384,
        jpeg_quality: int = 70,
        num_predict: int = 40,
        keep_alive: str = "10m",
        timeout: float = 90.0,
    ) -> None:
        self.model_name = model
        self.host = host.rstrip("/")
        self.max_image_size = max_image_size
        self.jpeg_quality = jpeg_quality
        self.num_predict = num_predict
        self.keep_alive = keep_alive
        self.timeout = timeout
        # Persistent HTTP keep-alive session avoids per-frame TCP handshake overhead.
        self._session = requests.Session()

    @staticmethod
    def list_installed_models(
        host: str = DEFAULT_OLLAMA_HOST,
        timeout: float = 2.0,
    ) -> List[str]:
        try:
            resp = requests.get(f"{host.rstrip('/')}/api/tags", timeout=timeout)
            resp.raise_for_status()
            payload = resp.json()
            return [
                str(item.get("name", ""))
                for item in payload.get("models", [])
                if item.get("name")
            ]
        except Exception:
            return []

    @classmethod
    def find_installed_vision_model(
        cls,
        host: str = DEFAULT_OLLAMA_HOST,
        preferred: Tuple[str, ...] = PREFERRED_VISION_MODELS,
    ) -> Optional[str]:
        installed = cls.list_installed_models(host=host)
        if not installed:
            return None
        for candidate in preferred:
            prefix = candidate.split(":")[0]
            for name in installed:
                if name == candidate or name.split(":")[0] == prefix:
                    return name
        return None

    def is_available(self) -> bool:
        installed = self.list_installed_models(host=self.host)
        base = self.model_name.split(":")[0]
        return any(name == self.model_name or name.split(":")[0] == base for name in installed)

    def _encode_image(self, image: Image.Image) -> str:
        rgb = image.convert("RGB")
        if max(rgb.size) > self.max_image_size:
            rgb = rgb.copy()
            rgb.thumbnail((self.max_image_size, self.max_image_size))
        buffer = io.BytesIO()
        rgb.save(buffer, format="JPEG", quality=self.jpeg_quality)
        return base64.b64encode(buffer.getvalue()).decode("utf-8")

    def analyze(self, image: Optional[Image.Image], instruction: str) -> Dict[str, Any]:
        if image is None:
            raise ValueError("Cannot run visual inference without an image.")

        start_time = time.perf_counter()
        image_b64 = self._encode_image(image)
        cleaned = (instruction or "").strip()
        # Use a concise prompt for the default describe instruction to keep
        # moondream fast (<1s warm on 4 GB VRAM) and avoid repetition loops.
        if not cleaned or cleaned.lower().rstrip(".!?") == "describe what is visible on my screen":
            prompt = "Briefly describe the screen in one sentence."
        else:
            prompt = cleaned

        resp = self._session.post(
            f"{self.host}/api/generate",
            json={
                "model": self.model_name,
                "prompt": prompt,
                "images": [image_b64],
                "stream": False,
                "keep_alive": self.keep_alive,
                "options": {
                    "num_predict": self.num_predict,
                },
            },
            timeout=self.timeout,
        )
        resp.raise_for_status()
        payload = resp.json()
        inference_time = time.perf_counter() - start_time
        text = str(payload.get("response", "")).strip()

        return {
            "response": {
                "instruction": instruction,
                "image_received": True,
                "decision": text or "(Empty response from local vision model.)",
                "is_mock": False,
            },
            "inference_time": inference_time,
            "backend": self.backend_name,
            "model": self.model_name,
            "is_mock": False,
        }


def create_vision_agent(
    backend: str = "auto",
    model: Optional[str] = None,
    delay: float = 2.0,
    host: str = DEFAULT_OLLAMA_HOST,
) -> Tuple[Any, str]:
    """Create a vision agent backend and return ``(agent, status_message)``."""
    selected = (backend or "auto").strip().lower()

    if selected == "mock":
        return (
            MockVisionAgent(delay=delay),
            f"Using MockVisionAgent (simulated {delay:.2f}s delay; no visual understanding).",
        )

    if selected == "ollama":
        chosen_model = model or OllamaVisionAgent.find_installed_vision_model(host=host) or "moondream"
        agent = OllamaVisionAgent(model=chosen_model, host=host)
        if not agent.is_available():
            raise RuntimeError(
                f"Ollama vision model '{chosen_model}' is not available at {host}. "
                f"Install it with: ollama pull {chosen_model}"
            )
        return (
            agent,
            f"Using OllamaVisionAgent with local model '{chosen_model}'.",
        )

    if selected == "auto":
        found = model or OllamaVisionAgent.find_installed_vision_model(host=host)
        if found:
            agent = OllamaVisionAgent(model=found, host=host)
            if agent.is_available():
                return (
                    agent,
                    f"Using OllamaVisionAgent with local model '{found}'.",
                )
        return (
            MockVisionAgent(delay=delay),
            (
                "No local Ollama vision model detected; falling back to "
                f"MockVisionAgent (simulated {delay:.2f}s delay; no visual understanding). "
                "To enable local vision on 4 GB VRAM, run: ollama pull moondream"
            ),
        )

    raise ValueError(f"Unsupported vision backend: {backend}")
