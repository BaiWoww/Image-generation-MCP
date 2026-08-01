"""
核心图片生成器
==============
封装火山方舟 ARK doubao-seedream 与 Agnes Image 2.1 Flash 图片生成 API，
支持文生图、图生图、多图生图、组图生成（仅 ARK），
提供图片下载、历史记录管理、风格一致性等功能。

支持的 Provider:
  - ark:   火山方舟 ARK doubao-seedream (文生图/图生图/多图生图/组图)
  - agnes: Agnes Image 2.1 Flash (文生图/图生图, 支持 ratio 宽高比)
"""

import base64
import json
import time
import uuid
from dataclasses import dataclass, asdict, field
from datetime import datetime
from pathlib import Path
from typing import Optional, Union

import httpx
from openai import OpenAI

from config import config
from prompt_styles import PromptBuilder, get_style, PROVIDER_ARK, PROVIDER_AGNES


@dataclass
class GenerationResult:
    id: str
    prompt: str
    full_prompt: str
    style_id: str
    style_name: str
    size: str
    output_format: str
    image_url: str
    local_path: str
    filename: str
    created_at: str
    composition: Optional[str] = None
    lighting: Optional[str] = None
    custom_suffix: str = ""
    status: str = "success"
    error: Optional[str] = None
    reference_images: list[str] = field(default_factory=list)
    sequential: bool = False
    sequence_id: Optional[str] = None
    sequence_index: Optional[int] = None
    sequence_total: Optional[int] = None
    provider: str = PROVIDER_ARK
    ratio: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "GenerationResult":
        return cls(**{k: data.get(k) for k in cls.__dataclass_fields__})


class ImageGenerator:
    """图片生成器：调用 ARK / Agnes API 生成二次元美图并管理本地存储"""

    def __init__(self):
        self.output_dir = config.OUTPUT_DIR
        self.history_file = config.HISTORY_FILE
        self._agent_client: Optional[OpenAI] = None
        self._standard_client: Optional[OpenAI] = None

    @property
    def agent_client(self) -> OpenAI:
        if self._agent_client is None:
            self._agent_client = OpenAI(
                base_url=config.ARK_BASE_URL,
                api_key=config.get_api_key(use_standard=False),
            )
        return self._agent_client

    @property
    def standard_client(self) -> OpenAI:
        if self._standard_client is None:
            self._standard_client = OpenAI(
                base_url=config.get_base_url(use_standard=True),
                api_key=config.get_api_key(use_standard=True),
            )
        return self._standard_client

    def _get_client(self, use_standard: bool = False) -> OpenAI:
        return self.standard_client if use_standard else self.agent_client

    # ==================== 单图生成（路由） ====================

    def generate(
        self,
        user_prompt: str,
        style_id: str = "cg_thick_paint",
        size: Optional[str] = None,
        output_format: Optional[str] = None,
        composition: Optional[str] = None,
        lighting: Optional[str] = None,
        custom_suffix: str = "",
        quality_boost: bool = True,
        watermark: Optional[bool] = None,
        reference_images: Optional[Union[str, list[str]]] = None,
        model: Optional[str] = None,
        provider: str = PROVIDER_ARK,
        ratio: Optional[str] = None,
    ) -> GenerationResult:
        """
        生成单张图片（文生图 / 图生图 / 多图生图）。
        根据 provider 路由到 ARK 或 Agnes API。
        """
        if provider == PROVIDER_AGNES:
            return self._generate_agnes(
                user_prompt=user_prompt,
                style_id=style_id,
                size=size,
                composition=composition,
                lighting=lighting,
                custom_suffix=custom_suffix,
                quality_boost=quality_boost,
                reference_images=reference_images,
                model=model,
                ratio=ratio,
            )
        return self._generate_ark(
            user_prompt=user_prompt,
            style_id=style_id,
            size=size,
            output_format=output_format,
            composition=composition,
            lighting=lighting,
            custom_suffix=custom_suffix,
            quality_boost=quality_boost,
            watermark=watermark,
            reference_images=reference_images,
            model=model,
        )

    # ==================== ARK 单图生成 ====================

    def _generate_ark(
        self,
        user_prompt: str,
        style_id: str = "cg_thick_paint",
        size: Optional[str] = None,
        output_format: Optional[str] = None,
        composition: Optional[str] = None,
        lighting: Optional[str] = None,
        custom_suffix: str = "",
        quality_boost: bool = True,
        watermark: Optional[bool] = None,
        reference_images: Optional[Union[str, list[str]]] = None,
        model: Optional[str] = None,
    ) -> GenerationResult:
        gen_id = uuid.uuid4().hex[:12]
        created_at = datetime.now().isoformat()

        style = get_style(style_id)
        style_name = style.name if style else "自定义"
        effective_size = size or (style.recommended_size if style else config.DEFAULT_SIZE)
        effective_format = output_format or config.DEFAULT_FORMAT
        effective_watermark = config.WATERMARK if watermark is None else watermark

        full_prompt = PromptBuilder.build(
            user_prompt=user_prompt,
            style_id=style_id,
            composition=composition,
            lighting=lighting,
            custom_suffix=custom_suffix,
            quality_boost=quality_boost,
        )

        has_ref = bool(reference_images)

        # 图生图/多图生图时：
        # - 配置了标准 API Key -> 使用标准 API + 专用 I2I 模型 (doubao-seedream-5-0-pro-260628)
        # - 未配置标准 API Key -> 回退 Agent Plan + 默认模型 (doubao-seedream-5.0-lite，同样支持图生图)
        if has_ref and config.has_standard_api():
            client = self._get_client(use_standard=True)
            effective_model = model or config.IMAGE_MODEL_I2I
        else:
            client = self._get_client(use_standard=False)
            effective_model = model or config.IMAGE_MODEL

        extra_body = {
            "watermark": effective_watermark,
            "output_format": effective_format,
        }

        ref_list: list[str] = []
        if has_ref:
            prepared = self._prepare_reference_images(reference_images)
            extra_body["image"] = prepared
            ref_list = [reference_images] if isinstance(reference_images, str) else reference_images

        try:
            response = client.images.generate(
                model=effective_model,
                prompt=full_prompt,
                size=effective_size,
                response_format="url",
                extra_body=extra_body,
            )

            image_url = response.data[0].url
            filename = f"{gen_id}_{int(time.time())}.{effective_format}"
            local_path = self._download_image(image_url, filename)

            result = GenerationResult(
                id=gen_id,
                prompt=user_prompt,
                full_prompt=full_prompt,
                style_id=style_id,
                style_name=style_name,
                size=effective_size,
                output_format=effective_format,
                image_url=image_url,
                local_path=str(local_path),
                filename=filename,
                created_at=created_at,
                composition=composition,
                lighting=lighting,
                custom_suffix=custom_suffix,
                status="success",
                reference_images=ref_list,
                provider=PROVIDER_ARK,
            )

            self._save_history(result)
            return result

        except Exception as e:
            result = GenerationResult(
                id=gen_id,
                prompt=user_prompt,
                full_prompt=full_prompt,
                style_id=style_id,
                style_name=style_name,
                size=effective_size,
                output_format=effective_format,
                image_url="",
                local_path="",
                filename="",
                created_at=created_at,
                composition=composition,
                lighting=lighting,
                custom_suffix=custom_suffix,
                status="failed",
                error=str(e),
                reference_images=ref_list,
                provider=PROVIDER_ARK,
            )
            self._save_history(result)
            raise

    # ==================== Agnes 单图生成 ====================

    def _generate_agnes(
        self,
        user_prompt: str,
        style_id: str = "cg_thick_paint",
        size: Optional[str] = None,
        composition: Optional[str] = None,
        lighting: Optional[str] = None,
        custom_suffix: str = "",
        quality_boost: bool = True,
        reference_images: Optional[Union[str, list[str]]] = None,
        model: Optional[str] = None,
        ratio: Optional[str] = None,
    ) -> GenerationResult:
        gen_id = uuid.uuid4().hex[:12]
        created_at = datetime.now().isoformat()

        style = get_style(style_id)
        style_name = style.name if style else "自定义"
        effective_size = size or (style.recommended_size if style else config.DEFAULT_SIZE)
        effective_model = model or config.AGNES_IMAGE_MODEL

        full_prompt = PromptBuilder.build(
            user_prompt=user_prompt,
            style_id=style_id,
            composition=composition,
            lighting=lighting,
            custom_suffix=custom_suffix,
            quality_boost=quality_boost,
        )

        has_ref = bool(reference_images)
        ref_list: list[str] = []
        if has_ref:
            ref_list = [reference_images] if isinstance(reference_images, str) else list(reference_images)

        # Agnes API 请求体结构: extra_body 是嵌套字段
        inner_extra = {"response_format": "url"}

        if has_ref:
            inner_extra["image"] = self._prepare_agnes_reference_images(reference_images)

        request_body: dict = {
            "model": effective_model,
            "prompt": full_prompt,
            "size": effective_size,
            "extra_body": inner_extra,
        }

        if ratio:
            request_body["ratio"] = ratio

        try:
            with httpx.Client(timeout=300.0) as http_client:
                resp = http_client.post(
                    f"{config.AGNES_BASE_URL}/images/generations",
                    headers={
                        "Authorization": f"Bearer {config.AGNES_API_KEY}",
                        "Content-Type": "application/json",
                    },
                    json=request_body,
                )
                resp.raise_for_status()
                data = resp.json()

            image_data = data["data"][0]
            image_url = image_data.get("url") or ""
            b64_data = image_data.get("b64_json")

            filename = f"{gen_id}_{int(time.time())}.png"

            if b64_data:
                local_path = self._save_base64_image(b64_data, filename)
                image_url = image_url or "(base64)"
            elif image_url:
                local_path = self._download_image(image_url, filename)
            else:
                raise ValueError("Agnes API 返回的响应中没有 url 或 b64_json")

            result = GenerationResult(
                id=gen_id,
                prompt=user_prompt,
                full_prompt=full_prompt,
                style_id=style_id,
                style_name=style_name,
                size=effective_size,
                output_format="png",
                image_url=image_url,
                local_path=str(local_path),
                filename=filename,
                created_at=created_at,
                composition=composition,
                lighting=lighting,
                custom_suffix=custom_suffix,
                status="success",
                reference_images=ref_list,
                provider=PROVIDER_AGNES,
                ratio=ratio,
            )

            self._save_history(result)
            return result

        except Exception as e:
            result = GenerationResult(
                id=gen_id,
                prompt=user_prompt,
                full_prompt=full_prompt,
                style_id=style_id,
                style_name=style_name,
                size=effective_size,
                output_format="png",
                image_url="",
                local_path="",
                filename="",
                created_at=created_at,
                composition=composition,
                lighting=lighting,
                custom_suffix=custom_suffix,
                status="failed",
                error=str(e),
                reference_images=ref_list,
                provider=PROVIDER_AGNES,
                ratio=ratio,
            )
            self._save_history(result)
            raise

    # ==================== 组图生成（仅 ARK） ====================

    def generate_sequence(
        self,
        user_prompt: str,
        style_id: str = "cg_thick_paint",
        max_images: int = 3,
        size: Optional[str] = None,
        output_format: Optional[str] = None,
        composition: Optional[str] = None,
        lighting: Optional[str] = None,
        custom_suffix: str = "",
        quality_boost: bool = True,
        watermark: Optional[bool] = None,
        reference_images: Optional[Union[str, list[str]]] = None,
        model: Optional[str] = None,
        provider: str = PROVIDER_ARK,
    ) -> list[GenerationResult]:
        """
        生成一组内容关联的图片（组图）。仅 ARK provider 支持。
        """
        if provider == PROVIDER_AGNES:
            raise ValueError("Agnes Image 2.1 Flash 不支持组图生成，请使用 ARK provider")

        sequence_id = uuid.uuid4().hex[:12]
        created_at = datetime.now().isoformat()

        style = get_style(style_id)
        style_name = style.name if style else "自定义"
        effective_size = size or (style.recommended_size if style else config.DEFAULT_SIZE)
        effective_format = output_format or config.DEFAULT_FORMAT
        effective_watermark = config.WATERMARK if watermark is None else watermark

        full_prompt = PromptBuilder.build(
            user_prompt=user_prompt,
            style_id=style_id,
            composition=composition,
            lighting=lighting,
            custom_suffix=custom_suffix,
            quality_boost=quality_boost,
        )

        has_ref = bool(reference_images)

        # 组图生成：
        # - 配置了标准 API Key -> 使用标准 API + 专用 I2I 模型
        # - 未配置标准 API Key -> 回退 Agent Plan + 默认模型 (doubao-seedream-5.0-lite 支持组图)
        if config.has_standard_api():
            client = self._get_client(use_standard=True)
            effective_model = model or config.IMAGE_MODEL_I2I
        else:
            client = self._get_client(use_standard=False)
            effective_model = model or config.IMAGE_MODEL

        ref_count = 0
        ref_list: list[str] = []

        extra_body = {
            "watermark": effective_watermark,
            "output_format": effective_format,
            "sequential_image_generation": "auto",
            "sequential_image_generation_options": {
                "max_images": max_images,
            },
        }

        if has_ref:
            prepared = self._prepare_reference_images(reference_images)
            extra_body["image"] = prepared
            if isinstance(reference_images, str):
                ref_list = [reference_images]
                ref_count = 1
            else:
                ref_list = list(reference_images)
                ref_count = len(ref_list)

            max_allowed = 15 - ref_count
            if max_images > max_allowed:
                extra_body["sequential_image_generation_options"]["max_images"] = max_allowed

        try:
            response = client.images.generate(
                model=effective_model,
                prompt=full_prompt,
                size=effective_size,
                response_format="url",
                extra_body=extra_body,
            )

            results: list[GenerationResult] = []
            total = len(response.data)

            for idx, image_data in enumerate(response.data):
                gen_id = uuid.uuid4().hex[:12]
                image_url = image_data.url
                filename = f"{gen_id}_{int(time.time())}_{idx}.{effective_format}"

                try:
                    local_path = self._download_image(image_url, filename)
                    result = GenerationResult(
                        id=gen_id,
                        prompt=user_prompt,
                        full_prompt=full_prompt,
                        style_id=style_id,
                        style_name=style_name,
                        size=effective_size,
                        output_format=effective_format,
                        image_url=image_url,
                        local_path=str(local_path),
                        filename=filename,
                        created_at=created_at,
                        composition=composition,
                        lighting=lighting,
                        custom_suffix=custom_suffix,
                        status="success",
                        reference_images=ref_list,
                        sequential=True,
                        sequence_id=sequence_id,
                        sequence_index=idx,
                        sequence_total=total,
                        provider=PROVIDER_ARK,
                    )
                except Exception as dl_err:
                    result = GenerationResult(
                        id=gen_id,
                        prompt=user_prompt,
                        full_prompt=full_prompt,
                        style_id=style_id,
                        style_name=style_name,
                        size=effective_size,
                        output_format=effective_format,
                        image_url=image_url,
                        local_path="",
                        filename="",
                        created_at=created_at,
                        status="failed",
                        error=f"下载失败: {dl_err}",
                        reference_images=ref_list,
                        sequential=True,
                        sequence_id=sequence_id,
                        sequence_index=idx,
                        sequence_total=total,
                        provider=PROVIDER_ARK,
                    )

                results.append(result)
                self._save_history(result)

            return results

        except Exception as e:
            gen_id = uuid.uuid4().hex[:12]
            result = GenerationResult(
                id=gen_id,
                prompt=user_prompt,
                full_prompt=full_prompt,
                style_id=style_id,
                style_name=style_name,
                size=effective_size,
                output_format=effective_format,
                image_url="",
                local_path="",
                filename="",
                created_at=created_at,
                composition=composition,
                lighting=lighting,
                custom_suffix=custom_suffix,
                status="failed",
                error=str(e),
                reference_images=ref_list,
                sequential=True,
                sequence_id=sequence_id,
                sequence_index=0,
                sequence_total=0,
                provider=PROVIDER_ARK,
            )
            self._save_history(result)
            raise

    # ==================== 批量生成 ====================

    def generate_batch(
        self,
        user_prompt: str,
        style_id: str = "cg_thick_paint",
        count: int = 4,
        **kwargs,
    ) -> list[GenerationResult]:
        results = []
        for i in range(count):
            try:
                result = self.generate(user_prompt, style_id=style_id, **kwargs)
                results.append(result)
            except Exception as e:
                results.append(GenerationResult(
                    id=uuid.uuid4().hex[:12],
                    prompt=user_prompt,
                    full_prompt="",
                    style_id=style_id,
                    style_name="",
                    size="",
                    output_format="",
                    image_url="",
                    local_path="",
                    filename="",
                    created_at=datetime.now().isoformat(),
                    status="failed",
                    error=str(e),
                ))
        return results

    # ==================== 风格配置文件 ====================

    def generate_with_profile(
        self,
        user_prompt: str,
        style_profile: dict,
        size: Optional[str] = None,
        output_format: Optional[str] = None,
        watermark: Optional[bool] = None,
        reference_images: Optional[Union[str, list[str]]] = None,
        provider: str = PROVIDER_ARK,
        ratio: Optional[str] = None,
    ) -> GenerationResult:
        """使用风格配置文件生成图片，确保多张图片风格一致"""
        return self.generate(
            user_prompt=user_prompt,
            style_id=style_profile.get("style_id", "cg_thick_paint"),
            size=size,
            output_format=output_format,
            composition=style_profile.get("composition"),
            lighting=style_profile.get("lighting"),
            custom_suffix=style_profile.get("custom_suffix", ""),
            quality_boost=style_profile.get("quality_boost", True),
            watermark=watermark,
            reference_images=reference_images,
            provider=provider,
            ratio=ratio,
        )

    # ==================== 参考图处理 ====================

    def _prepare_reference_images(
        self, images: Union[str, list[str]]
    ) -> Union[str, list[str]]:
        """ARK 参考图处理：本地文件转 base64"""
        if isinstance(images, str):
            return self._prepare_single_image(images)
        return [self._prepare_single_image(img) for img in images]

    def _prepare_single_image(self, image: str) -> str:
        if image.startswith(("http://", "https://")):
            return image
        path = Path(image)
        if path.exists():
            return base64.b64encode(path.read_bytes()).decode("utf-8")
        return image

    def _prepare_agnes_reference_images(
        self, images: Union[str, list[str]]
    ) -> list[str]:
        """Agnes 参考图处理：本地文件转 Data URI，始终返回数组"""
        if isinstance(images, str):
            return [self._prepare_agnes_single_image(images)]
        return [self._prepare_agnes_single_image(img) for img in images]

    def _prepare_agnes_single_image(self, image: str) -> str:
        if image.startswith(("http://", "https://")):
            return image
        if image.startswith("data:"):
            return image
        path = Path(image)
        if path.exists():
            ext = path.suffix.lower().lstrip(".")
            mime_map = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "webp": "webp", "gif": "gif"}
            mime = mime_map.get(ext, "png")
            b64 = base64.b64encode(path.read_bytes()).decode("utf-8")
            return f"data:image/{mime};base64,{b64}"
        return image

    # ==================== 图片下载/保存 ====================

    def _download_image(self, url: str, filename: str) -> Path:
        filepath = self.output_dir / filename
        with httpx.Client(timeout=120.0) as http_client:
            resp = http_client.get(url)
            resp.raise_for_status()
            filepath.write_bytes(resp.content)
        return filepath

    def _save_base64_image(self, b64_data: str, filename: str) -> Path:
        filepath = self.output_dir / filename
        filepath.write_bytes(base64.b64decode(b64_data))
        return filepath

    # ==================== 文件上传 ====================

    def save_upload(self, content: bytes, original_name: str) -> Path:
        ext = Path(original_name).suffix or ".png"
        filename = f"upload_{uuid.uuid4().hex[:8]}_{int(time.time())}{ext}"
        filepath = config.UPLOAD_DIR / filename
        filepath.write_bytes(content)
        return filepath

    # ==================== 历史记录 ====================

    def _save_history(self, result: GenerationResult):
        history = self._load_history()
        history.append(result.to_dict())
        if len(history) > 500:
            history = history[-500:]
        self.history_file.parent.mkdir(parents=True, exist_ok=True)
        self.history_file.write_text(
            json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def _load_history(self) -> list[dict]:
        if self.history_file.exists():
            try:
                return json.loads(self.history_file.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, IOError):
                return []
        return []

    def get_history(self, limit: int = 20, offset: int = 0) -> list[dict]:
        history = self._load_history()
        history.reverse()
        return history[offset : offset + limit]

    def get_by_id(self, gen_id: str) -> Optional[dict]:
        history = self._load_history()
        for item in history:
            if item.get("id") == gen_id:
                return item
        return None

    def delete_history(self, gen_id: str) -> bool:
        history = self._load_history()
        new_history = [h for h in history if h.get("id") != gen_id]
        if len(new_history) == len(history):
            return False
        item = next((h for h in history if h.get("id") == gen_id), None)
        if item and item.get("local_path"):
            p = Path(item["local_path"])
            if p.exists():
                p.unlink()
        self.history_file.write_text(
            json.dumps(new_history, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return True

    def clear_history(self) -> int:
        history = self._load_history()
        count = len(history)
        self.history_file.write_text("[]", encoding="utf-8")
        for item in history:
            if item.get("local_path"):
                p = Path(item["local_path"])
                if p.exists():
                    p.unlink()
        return count


_generator: Optional[ImageGenerator] = None


def get_generator() -> ImageGenerator:
    global _generator
    if _generator is None:
        _generator = ImageGenerator()
    return _generator
