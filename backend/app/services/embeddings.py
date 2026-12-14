import asyncio
import logging
from typing import Sequence

import httpx
import numpy as np

from app.config import get_settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    def __init__(self) -> None:
        self._model = None
        self._lock = asyncio.Lock()

    def _resolve_device_and_dtype(self):
        import torch

        settings = get_settings()
        device = settings.embedding_device
        if device == "auto":
            if torch.cuda.is_available():
                device = "cuda:0"
            elif torch.backends.mps.is_available():
                device = "mps"
            else:
                device = "cpu"

        dtype_str = settings.embedding_dtype.lower()
        if dtype_str == "auto":
            if device.startswith("cuda"):
                major, _minor = torch.cuda.get_device_capability(device)
                # Volta (sm_70, e.g. Tesla V100) lacks native bf16 and can overflow in fp16
                dtype = torch.float32 if major < 8 else torch.bfloat16
            elif device == "mps":
                dtype = torch.float16
            else:
                dtype = torch.float32
        elif dtype_str in ("fp32", "float32"):
            dtype = torch.float32
        elif dtype_str in ("bf16", "bfloat16"):
            dtype = torch.bfloat16
        elif dtype_str in ("fp16", "float16"):
            dtype = torch.float16
        else:
            dtype = torch.float32

        return device, dtype

    def _load_local_model_sync(self):
        from sentence_transformers import SentenceTransformer

        settings = get_settings()
        device, dtype = self._resolve_device_and_dtype()
        logger.info(
            "Loading embedding model %s (dim=%d, device=%s, dtype=%s)",
            settings.embedding_model,
            settings.embedding_dim,
            device,
            dtype,
        )
        model = SentenceTransformer(
            settings.embedding_model,
            device=device,
            truncate_dim=settings.embedding_dim,
            model_kwargs={
                "dtype": dtype,
                "attn_implementation": "sdpa",
            },
        )
        return model

    async def ensure_loaded(self) -> None:
        settings = get_settings()
        if settings.embedding_api_base_url:
            return
        if self._model is not None:
            return
        async with self._lock:
            if self._model is None:
                self._model = await asyncio.to_thread(self._load_local_model_sync)

    @staticmethod
    def _normalize(vec: Sequence[float], dim: int) -> list[float]:
        arr = np.asarray(vec, dtype=np.float32)[:dim]
        norm = float(np.linalg.norm(arr))
        if norm > 0.0:
            arr = arr / norm
        return arr.tolist()

    async def embed_text(self, text: str) -> list[float]:
        settings = get_settings()
        if settings.embedding_api_base_url:
            base = settings.embedding_api_base_url.rstrip("/")
            headers = {"Content-Type": "application/json"}
            if settings.embedding_api_key:
                headers["Authorization"] = f"Bearer {settings.embedding_api_key}"
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(
                    f"{base}/v1/embeddings",
                    headers=headers,
                    json={
                        "model": settings.embedding_model,
                        "input": text,
                        "dimensions": settings.embedding_dim,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                raw_vec = data["data"][0]["embedding"]
                return self._normalize(raw_vec, settings.embedding_dim)

        await self.ensure_loaded()
        assert self._model is not None

        def _encode() -> list[float]:
            vec = self._model.encode(
                text,
                normalize_embeddings=True,
                convert_to_numpy=True,
            )
            return self._normalize(vec, settings.embedding_dim)

        return await asyncio.to_thread(_encode)

    async def embed_thought(self, title: str, description: str) -> list[float]:
        combined = f"{title.strip()}. {description.strip()}"
        return await self.embed_text(combined)


embedding_service = EmbeddingService()
