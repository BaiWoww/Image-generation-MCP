"""
二次元美图生成器 - FastAPI Web 服务
===================================
提供 Web UI + REST API，支持文生图、图生图、多图生图、组图生成，
风格预设、构图/光线选择、风格一致性配置、批量生成与历史管理。
"""

from pathlib import Path
from typing import Optional, Union

from fastapi import FastAPI, HTTPException, Query, UploadFile, File
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from config import config
from prompt_styles import (
    STYLE_PRESETS,
    COMPOSITION_PRESETS,
    LIGHTING_PRESETS,
    AGNES_RATIO_PRESETS,
    AGNES_SIZE_PRESETS,
    PROVIDER_ARK,
    PROVIDER_AGNES,
    PROVIDER_LIST,
    PromptBuilder,
    list_styles,
    get_style,
    list_categories,
)
from image_generator import get_generator


app = FastAPI(
    title="二次元美图生成器",
    description="基于火山方舟 ARK doubao-seedream 的二次元/CG 高质量图片生成服务，支持文生图、图生图、组图生成、风格预设、风格一致性、MCP 服务器",
    version="2.0.0",
)


# ==================== Pydantic 请求模型 ====================


class GenerateRequest(BaseModel):
    user_prompt: str = Field(..., description="用户自定义提示词", min_length=1)
    style_id: str = Field("cg_thick_paint", description="风格预设 ID")
    provider: str = Field(PROVIDER_ARK, description="生成 Provider: ark / agnes")
    size: Optional[str] = Field(None, description="图片尺寸: 1K / 2K / 3K(Agnes) / 4K")
    ratio: Optional[str] = Field(None, description="宽高比(Agnes): 1:1 / 3:4 / 16:9 等")
    output_format: Optional[str] = Field(None, description="输出格式(仅ARK): png / jpeg / webp")
    composition: Optional[str] = Field(None, description="构图预设")
    lighting: Optional[str] = Field(None, description="光线预设")
    custom_suffix: str = Field("", description="自定义风格后缀")
    quality_boost: bool = Field(True, description="是否添加质量增强词")
    watermark: Optional[bool] = Field(None, description="是否添加水印(仅ARK)")
    reference_images: Optional[Union[str, list[str]]] = Field(
        None, description="参考图片 URL 或本地路径（单个或列表 2-14 张）"
    )
    model: Optional[str] = Field(None, description="覆盖默认模型")


class SequenceRequest(BaseModel):
    user_prompt: str = Field(..., description="用户自定义提示词", min_length=1)
    style_id: str = Field("cg_thick_paint", description="风格预设 ID")
    max_images: int = Field(3, ge=1, le=15, description="组图最大生成数量")
    size: Optional[str] = Field(None, description="图片尺寸")
    output_format: Optional[str] = Field(None, description="输出格式")
    composition: Optional[str] = Field(None, description="构图预设")
    lighting: Optional[str] = Field(None, description="光线预设")
    custom_suffix: str = Field("", description="自定义风格后缀")
    quality_boost: bool = Field(True, description="是否添加质量增强词")
    watermark: Optional[bool] = Field(None, description="是否添加水印")
    reference_images: Optional[Union[str, list[str]]] = Field(
        None, description="参考图片 URL 或本地路径"
    )
    model: Optional[str] = Field(None, description="覆盖默认模型")


class BatchGenerateRequest(BaseModel):
    user_prompt: str = Field(..., min_length=1)
    style_id: str = "cg_thick_paint"
    provider: str = PROVIDER_ARK
    count: int = Field(4, ge=1, le=10)
    size: Optional[str] = None
    ratio: Optional[str] = None
    output_format: Optional[str] = None
    composition: Optional[str] = None
    lighting: Optional[str] = None
    custom_suffix: str = ""
    quality_boost: bool = True
    watermark: Optional[bool] = None
    reference_images: Optional[Union[str, list[str]]] = None


class StyleProfileRequest(BaseModel):
    user_prompt: str = Field(..., min_length=1)
    style_profile: dict = Field(..., description="风格配置文件")
    provider: str = PROVIDER_ARK
    size: Optional[str] = None
    ratio: Optional[str] = None
    output_format: Optional[str] = None
    watermark: Optional[bool] = None
    reference_images: Optional[Union[str, list[str]]] = None


class CreateProfileRequest(BaseModel):
    name: str = Field("", description="配置文件名称")
    style_id: str = "cg_thick_paint"
    composition: Optional[str] = None
    lighting: Optional[str] = None
    custom_suffix: str = ""
    quality_boost: bool = True


# ==================== API 路由 - 预设查询 ====================


@app.get("/api/styles")
async def api_list_styles(category: Optional[str] = None):
    """获取所有风格预设列表"""
    return {"styles": list_styles(category), "categories": list_categories()}


@app.get("/api/styles/{style_id}")
async def api_get_style(style_id: str):
    """获取指定风格预设详情"""
    style = get_style(style_id)
    if not style:
        raise HTTPException(status_code=404, detail=f"风格 '{style_id}' 不存在")
    return {
        "id": style.id,
        "name": style.name,
        "description": style.description,
        "category": style.category.value,
        "tags": style.tags,
        "recommended_size": style.recommended_size,
        "example_prompt": style.example_prompt,
        "prompt_suffix": style.prompt_suffix,
    }


@app.get("/api/compositions")
async def api_list_compositions():
    """获取构图预设列表"""
    return {"compositions": COMPOSITION_PRESETS}


@app.get("/api/lightings")
async def api_list_lightings():
    """获取光线预设列表"""
    return {"lightings": LIGHTING_PRESETS}


@app.get("/api/providers")
async def api_list_providers():
    """获取可用的图片生成 Provider 列表"""
    providers = []
    if config.AGENT_API_KEY or config.ARK_API_KEY:
        providers.append({
            "id": PROVIDER_ARK,
            "name": "火山方舟 ARK (doubao-seedream)",
            "features": ["文生图", "图生图", "多图生图", "组图生成"],
            "sizes": ["1K", "2K", "4K"],
            "formats": ["png", "jpeg", "webp"],
            "watermark": True,
            "sequential": True,
            "uses_standard": config.has_standard_api(),
        })
    if config.has_agnes():
        providers.append({
            "id": PROVIDER_AGNES,
            "name": "Agnes Image 2.1 Flash",
            "features": ["文生图", "图生图", "高信息密度优化", "构图保留"],
            "sizes": AGNES_SIZE_PRESETS,
            "ratios": list(AGNES_RATIO_PRESETS.keys()),
            "watermark": False,
            "sequential": False,
        })
    return {"providers": providers}


@app.get("/api/ratios")
async def api_list_ratios():
    """获取宽高比预设列表（Agnes 专用）"""
    return {"ratios": AGNES_RATIO_PRESETS}


# ==================== API 路由 - 图片生成 ====================


@app.post("/api/generate")
async def api_generate(req: GenerateRequest):
    """
    生成单张图片。支持 ARK 和 Agnes 两种 Provider。
    - 无参考图: 文生图
    - 单张参考图: 单图生图
    - 多张参考图(2-14): 多图生图
    """
    config.validate()
    try:
        gen = get_generator()
        result = gen.generate(
            user_prompt=req.user_prompt,
            style_id=req.style_id,
            size=req.size,
            output_format=req.output_format,
            composition=req.composition,
            lighting=req.lighting,
            custom_suffix=req.custom_suffix,
            quality_boost=req.quality_boost,
            watermark=req.watermark,
            reference_images=req.reference_images,
            model=req.model,
            provider=req.provider,
            ratio=req.ratio,
        )
        return result.to_dict()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/generate/sequence")
async def api_generate_sequence(req: SequenceRequest):
    """
    生成一组内容关联的图片（组图）。
    - 无参考图: 文生组图（最多 15 张）
    - 单张参考图: 单图生组图（最多 14 张）
    - 多张参考图(2-14): 多图生组图（参考图数 + 生成数 ≤ 15）
    """
    config.validate()
    try:
        gen = get_generator()
        results = gen.generate_sequence(
            user_prompt=req.user_prompt,
            style_id=req.style_id,
            max_images=req.max_images,
            size=req.size,
            output_format=req.output_format,
            composition=req.composition,
            lighting=req.lighting,
            custom_suffix=req.custom_suffix,
            quality_boost=req.quality_boost,
            watermark=req.watermark,
            reference_images=req.reference_images,
            model=req.model,
        )
        return {
            "sequence_id": results[0].sequence_id if results else None,
            "total": len(results),
            "results": [r.to_dict() for r in results],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/generate/batch")
async def api_generate_batch(req: BatchGenerateRequest):
    """批量生成多张独立图片"""
    config.validate()
    try:
        gen = get_generator()
        results = gen.generate_batch(
            user_prompt=req.user_prompt,
            style_id=req.style_id,
            count=req.count,
            size=req.size,
            output_format=req.output_format,
            composition=req.composition,
            lighting=req.lighting,
            custom_suffix=req.custom_suffix,
            quality_boost=req.quality_boost,
            watermark=req.watermark,
            reference_images=req.reference_images,
            provider=req.provider,
            ratio=req.ratio,
        )
        return {"results": [r.to_dict() for r in results]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/generate/profile")
async def api_generate_with_profile(req: StyleProfileRequest):
    """使用风格配置文件生成图片（保持风格一致性）"""
    config.validate()
    try:
        gen = get_generator()
        result = gen.generate_with_profile(
            user_prompt=req.user_prompt,
            style_profile=req.style_profile,
            size=req.size,
            output_format=req.output_format,
            watermark=req.watermark,
            reference_images=req.reference_images,
            provider=req.provider,
            ratio=req.ratio,
        )
        return result.to_dict()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== API 路由 - 工具 ====================


@app.post("/api/profile/create")
async def api_create_profile(req: CreateProfileRequest):
    """创建风格配置文件"""
    profile = PromptBuilder.create_style_profile(
        style_id=req.style_id,
        composition=req.composition,
        lighting=req.lighting,
        custom_suffix=req.custom_suffix,
        quality_boost=req.quality_boost,
        name=req.name,
    )
    return {"profile": profile}


@app.post("/api/preview-prompt")
async def api_preview_prompt(req: GenerateRequest):
    """预览构建后的完整提示词（不生成图片）"""
    try:
        full_prompt = PromptBuilder.build(
            user_prompt=req.user_prompt,
            style_id=req.style_id,
            composition=req.composition,
            lighting=req.lighting,
            custom_suffix=req.custom_suffix,
            quality_boost=req.quality_boost,
        )
        return {"full_prompt": full_prompt}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/upload")
async def api_upload_file(file: UploadFile = File(...)):
    """上传参考图片文件，返回本地路径供生成时使用"""
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="仅支持图片文件")

    content = await file.read()
    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="图片大小不能超过 20MB")

    gen = get_generator()
    filepath = gen.save_upload(content, file.filename or "upload.png")
    return {
        "path": str(filepath),
        "filename": filepath.name,
        "url": f"/api/uploads/{filepath.name}",
        "size": len(content),
    }


# ==================== API 路由 - 历史记录 ====================


@app.get("/api/history")
async def api_get_history(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    """获取生成历史"""
    gen = get_generator()
    return {"history": gen.get_history(limit=limit, offset=offset)}


@app.get("/api/history/{gen_id}")
async def api_get_history_item(gen_id: str):
    """获取指定历史记录"""
    gen = get_generator()
    item = gen.get_by_id(gen_id)
    if not item:
        raise HTTPException(status_code=404, detail="记录不存在")
    return item


@app.delete("/api/history/{gen_id}")
async def api_delete_history(gen_id: str):
    """删除指定历史记录"""
    gen = get_generator()
    if not gen.delete_history(gen_id):
        raise HTTPException(status_code=404, detail="记录不存在")
    return {"message": "已删除"}


@app.delete("/api/history")
async def api_clear_history():
    """清空所有历史记录"""
    gen = get_generator()
    count = gen.clear_history()
    return {"message": f"已清空 {count} 条记录"}


# ==================== 静态文件服务 ====================


@app.get("/api/images/{filename}")
async def api_get_image(filename: str):
    """获取生成的图片文件"""
    filepath = config.OUTPUT_DIR / filename
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="图片不存在")
    return FileResponse(filepath)


@app.get("/api/uploads/{filename}")
async def api_get_upload(filename: str):
    """获取上传的参考图片文件"""
    filepath = config.UPLOAD_DIR / filename
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="文件不存在")
    return FileResponse(filepath)


app.mount("/static", StaticFiles(directory=str(config.STATIC_DIR)), name="static")


@app.get("/")
async def index():
    return FileResponse(str(config.STATIC_DIR / "index.html"))


# ==================== 启动 ====================


def main():
    import uvicorn

    print("=" * 60)
    print("  二次元美图生成器 v2.0.0")
    print("  文生图 | 图生图 | 多图生图 | 组图生成")
    print("=" * 60)

    try:
        config.validate()
        if config.has_standard_api():
            print(f"  Agent Plan API Key: {config.AGENT_API_KEY[:8]}****" if config.AGENT_API_KEY else "  [未配置] Agent Plan API Key")
            print(f"  标准 API Key: {config.ARK_API_KEY[:8]}****")
            print(f"  文生图模型: {config.IMAGE_MODEL} (Agent Plan)")
            print(f"  图生图/组图模型: {config.IMAGE_MODEL_I2I} (标准 API)")
        else:
            print(f"  Agent Plan API Key: {config.AGENT_API_KEY[:8]}****" if config.AGENT_API_KEY else "  [未配置] Agent Plan API Key")
            print("  [未配置] 标准 API Key (可选, 图生图/组图由 Agent Plan 覆盖)")
            print(f"  文生图/图生图/组图模型: {config.IMAGE_MODEL} (Agent Plan, 支持全部功能)")
    except ValueError as e:
        print(f"\n  [警告] {e}")
        print("  Web UI 可访问，但图片生成功能不可用。\n")

    print(f"\n  Web UI: http://{config.HOST}:{config.PORT}")
    print(f"  API 文档: http://{config.HOST}:{config.PORT}/docs")
    print(f"  MCP 服务器: python mcp_server.py")
    print("=" * 60 + "\n")

    uvicorn.run(app, host=config.HOST, port=config.PORT)


if __name__ == "__main__":
    main()
