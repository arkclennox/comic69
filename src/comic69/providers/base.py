from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from PIL import Image


class ImageProvider(ABC):
    name = "base"

    @abstractmethod
    def generate(
        self,
        prompt: str,
        *,
        width: int,
        height: int,
        negative: str = "",
        refs: list[Path] | None = None,
        seed: int | None = None,
    ) -> Image.Image:
        """Return one image for the prompt. refs are reference pictures (characters, style)."""


class LLMProvider(ABC):
    name = "base"

    @abstractmethod
    def complete(self, prompt: str, *, system: str = "", images: list[Path] | None = None) -> str:
        """Answer a prompt. images are attached for vision-capable models."""


def aspect_ratio(width: int, height: int) -> str:
    """Closest common aspect ratio string, e.g. 2:3, for APIs that take ratios instead of sizes."""
    options = ["1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9", "1:4", "4:1"]
    target = width / height

    def val(s: str) -> float:
        a, b = s.split(":")
        return int(a) / int(b)

    return min(options, key=lambda s: abs(val(s) - target))
