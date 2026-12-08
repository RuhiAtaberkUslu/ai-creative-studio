"""Yerel ComfyUI görsel sağlayıcısı.

ComfyUI HTTP API'si üzerinden çalışır:
``POST /prompt`` ile iş kuyruğa atılır, ``GET /history/{id}`` ile sonuç
beklenir, ``GET /view`` ile görsel indirilir. İş akışı (workflow) JSON'u bu
paketin ``workflows/`` klasöründen yüklenir ve parametreler enjekte edilir.
"""

from __future__ import annotations

import contextlib
import copy
import json
import random
import time
import uuid
from pathlib import Path

import httpx

from app.core.errors import ProviderNotConfigured, ProviderUnavailable
from app.providers.base import ImageProvider, ImageResult, ProviderHealth


class ComfyUIImageProvider(ImageProvider):
    name = "comfyui"

    def __init__(
        self,
        *,
        base_url: str,
        workflow_name: str = "default_txt2img",
        workflow_dir: str | Path | None = None,
        timeout: float = 600.0,
        poll_interval: float = 2.0,
        max_wait: float = 600.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.workflow_name = workflow_name
        self.workflow_dir = (
            Path(workflow_dir)
            if workflow_dir is not None
            else Path(__file__).parent / "workflows"
        )
        self.timeout = timeout
        self.poll_interval = poll_interval
        self.max_wait = max_wait
        self._client = client

    def _client_ctx(self) -> contextlib.AbstractContextManager[httpx.Client]:
        if self._client is not None:
            return contextlib.nullcontext(self._client)
        return httpx.Client(timeout=self.timeout)

    def _workflow_path(self) -> Path:
        return self.workflow_dir / f"{self.workflow_name}.json"

    def _load_workflow(self) -> dict:
        path = self._workflow_path()
        if not path.exists():
            raise ProviderNotConfigured(
                f"ComfyUI workflow bulunamadı: {path.name}. infra/comfyui/workflows "
                "altına eklendiğinden emin olun."
            )
        return json.loads(path.read_text(encoding="utf-8"))

    def _build_graph(
        self,
        prompt: str,
        negative_prompt: str | None,
        width: int,
        height: int,
        seed: int | None,
    ) -> dict:
        graph = copy.deepcopy(self._load_workflow())

        sampler_id = next(
            (
                node_id
                for node_id, node in graph.items()
                if node.get("class_type") == "KSampler"
            ),
            None,
        )
        if sampler_id is None:
            raise ProviderNotConfigured("Workflow içinde KSampler düğümü yok.")

        inputs = graph[sampler_id]["inputs"]
        positive = inputs.get("positive")
        negative = inputs.get("negative")
        if isinstance(positive, list) and positive:
            graph[positive[0]]["inputs"]["text"] = prompt
        if negative_prompt and isinstance(negative, list) and negative:
            graph[negative[0]]["inputs"]["text"] = negative_prompt

        inputs["seed"] = seed if seed is not None else random.randint(0, 2**31 - 1)

        for node in graph.values():
            if node.get("class_type") == "EmptyLatentImage":
                node["inputs"]["width"] = width
                node["inputs"]["height"] = height

        return graph

    def _wait_for_history(self, client: httpx.Client, prompt_id: str) -> dict:
        deadline = time.monotonic() + self.max_wait
        while True:
            response = client.get(f"{self.base_url}/history/{prompt_id}")
            if response.status_code == 200:
                entry = response.json().get(prompt_id)
                if entry and entry.get("outputs"):
                    return entry
            if time.monotonic() >= deadline:
                raise ProviderUnavailable("ComfyUI sonuç zaman aşımına uğradı.")
            time.sleep(self.poll_interval)

    def _fetch_images(self, client: httpx.Client, history: dict) -> list[bytes]:
        images: list[bytes] = []
        for output in history.get("outputs", {}).values():
            for image in output.get("images", []):
                response = client.get(
                    f"{self.base_url}/view",
                    params={
                        "filename": image.get("filename", ""),
                        "subfolder": image.get("subfolder", ""),
                        "type": image.get("type", "output"),
                    },
                )
                if response.status_code == 200:
                    images.append(response.content)
        return images

    def generate(
        self,
        prompt: str,
        *,
        width: int = 1024,
        height: int = 1024,
        seed: int | None = None,
        negative_prompt: str | None = None,
    ) -> ImageResult:
        # Ürün kuralı: üretilen görsellerde İNSAN YOK (sağlayıcı seviyesinde zorunlu).
        from app.services.image_policy import enforce_no_humans, merge_negative

        prompt = enforce_no_humans(prompt)
        negative_prompt = merge_negative(negative_prompt)

        graph = self._build_graph(prompt, negative_prompt, width, height, seed)
        client_id = str(uuid.uuid4())

        with self._client_ctx() as client:
            try:
                response = client.post(
                    f"{self.base_url}/prompt",
                    json={"prompt": graph, "client_id": client_id},
                )
            except httpx.HTTPError as exc:
                raise ProviderUnavailable(f"ComfyUI'ye ulaşılamadı: {exc}") from exc

            if response.status_code != 200:
                raise ProviderUnavailable(
                    f"ComfyUI /prompt HTTP {response.status_code}: {response.text[:200]}"
                )

            prompt_id = response.json().get("prompt_id")
            if not prompt_id:
                raise ProviderUnavailable("ComfyUI prompt_id döndürmedi.")

            history = self._wait_for_history(client, prompt_id)
            images = self._fetch_images(client, history)

        if not images:
            raise ProviderUnavailable("ComfyUI görsel üretmedi.")
        return ImageResult(images=images, prompt=prompt, raw=history)

    def _workflow_checkpoint(self) -> str | None:
        try:
            graph = self._load_workflow()
        except ProviderNotConfigured:
            return None
        for node in graph.values():
            if node.get("class_type") == "CheckpointLoaderSimple":
                return node.get("inputs", {}).get("ckpt_name")
        return None

    def health(self) -> ProviderHealth:
        workflow_ok = self._workflow_path().exists()
        checkpoint_ok = True
        checkpoint_note = ""

        try:
            with self._client_ctx() as client:
                response = client.get(f"{self.base_url}/system_stats")
                reachable = response.status_code == 200
                if reachable:
                    wanted = self._workflow_checkpoint()
                    if wanted:
                        info = client.get(
                            f"{self.base_url}/object_info/CheckpointLoaderSimple"
                        )
                        if info.status_code == 200:
                            names = (
                                info.json()
                                .get("CheckpointLoaderSimple", {})
                                .get("input", {})
                                .get("required", {})
                                .get("ckpt_name", [[]])[0]
                            )
                            if wanted not in names:
                                checkpoint_ok = False
                                checkpoint_note = f"; checkpoint '{wanted}' yüklü değil"
        except Exception as exc:  # noqa: BLE001 - durum raporu
            return ProviderHealth(self.name, workflow_ok, False, type(exc).__name__)

        detail = "erişilebilir" if reachable else f"HTTP {response.status_code}"
        if not workflow_ok:
            detail += "; workflow eksik"
        detail += checkpoint_note

        return ProviderHealth(
            name=self.name,
            configured=workflow_ok and checkpoint_ok,
            reachable=reachable,
            detail=detail,
        )
