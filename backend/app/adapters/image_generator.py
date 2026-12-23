from typing import Protocol

from app.schemas import GenerateImageRequest, GenerateVideoRequest, RemoteImageItem

ADAPTER_TEMPLATE_SNIPPET = """# Custom media generator adapter placeholder.
# Implement ImageGeneratorAdapter to connect your own Colab inference endpoint.
"""


class GeneratorNotConfiguredError(RuntimeError):
    """Raised when no image generation pipeline is wired yet."""


class ImageGeneratorAdapter(Protocol):
    """Contract for Colab-backed image and video generation."""

    def is_configured(self) -> bool: ...

    def generate(self, req: GenerateImageRequest) -> RemoteImageItem: ...

    def generate_video(self, req: GenerateVideoRequest) -> RemoteImageItem: ...


class UnconfiguredImageGeneratorAdapter:
    """Default clean adapter when no generator is connected."""

    def is_configured(self) -> bool:
        return False

    def generate(self, req: GenerateImageRequest) -> RemoteImageItem:
        raise GeneratorNotConfiguredError("Nenhum gerador conectado.")

    def generate_video(self, req: GenerateVideoRequest) -> RemoteImageItem:
        raise GeneratorNotConfiguredError("Nenhum gerador conectado.")
