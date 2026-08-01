#!/usr/bin/env python3
"""
二次元美图生成器 - MCP 服务器
==============================
作为本地 MCP (Model Context Protocol) 服务器运行，
供 AI 智能体调用图片生成能力。

纯 Python 实现 MCP 协议（JSON-RPC 2.0 over stdio），无需安装 mcp 包。

配置方式（opencode.json）:
{
  "mcp": {
    "anime-image-mcp": {
      "type": "local",
      "command": ["python", "D:/projects/image_MCP/mcp_server.py"]
    }
  }
}

提供的 Tools:
  - generate_anime_image:  生成单张二次元美图（文生图/图生图/多图生图）
  - generate_sequence:     生成一组内容关联的组图（文生组图/单图生组图/多图生组图）
  - generate_batch:        批量生成多张独立图片
  - generate_with_profile: 使用风格配置文件生成（保持风格一致性）
  - list_styles:           列出所有风格预设
  - get_style_detail:      获取风格预设详情
  - list_compositions:     列出构图预设
  - list_lightings:        列出光线预设
  - create_style_profile:  创建风格配置文件
  - preview_prompt:        预览完整提示词
  - get_history:           获取生成历史
  - get_image_info:        获取指定图片信息
"""

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from config import config
from prompt_styles import (
    list_styles,
    get_style,
    list_categories,
    COMPOSITION_PRESETS,
    LIGHTING_PRESETS,
    AGNES_RATIO_PRESETS,
    AGNES_SIZE_PRESETS,
    PROVIDER_ARK,
    PROVIDER_AGNES,
    PROVIDER_LIST,
    PromptBuilder,
)
from image_generator import get_generator

SERVER_NAME = "anime-image-generator"
SERVER_VERSION = "2.0.0"
PROTOCOL_VERSION = "2024-11-05"


# ==================== Tool 定义 ====================


def get_tools() -> list[dict]:
    return [
        {
            "name": "generate_anime_image",
            "description": (
                "生成一张高质量的二次元美图。支持文生图、图生图、多图生图三种模式：\n"
                "- 无 reference_images: 文生图（文本提示词 -> 单张图片）\n"
                "- reference_images 为单个 URL: 单图生图（1张参考图 + 文本 -> 单张图片）\n"
                "- reference_images 为列表(2-14张): 多图生图（多张参考图 + 文本 -> 单张图片）\n"
                "内置 16 种风格预设，自动组合风格后缀+质量增强词。"
                "生成后图片保存到本地 output 目录，返回图片路径和完整信息。"
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "user_prompt": {
                        "type": "string",
                        "description": "用户自定义提示词，描述想要的画面内容。例如：银发少女站在星空下，手持发光的法杖",
                    },
                    "style_id": {
                        "type": "string",
                        "description": "风格预设 ID。可选值见 list_styles 工具。默认: cg_thick_paint",
                        "default": "cg_thick_paint",
                    },
                    "reference_images": {
                        "description": "参考图片。可以是单个 URL/路径字符串，或 URL/路径列表(2-14张)。不传则为纯文生图。支持 http(s) URL 或本地文件路径。",
                        "oneOf": [
                            {"type": "string"},
                            {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 14},
                        ],
                    },
                    "model": {
                        "type": "string",
                        "description": "覆盖默认模型。通常无需设置: 文生图/图生图默认均使用 doubao-seedream-5.0-lite（Agent Plan），配置标准 API Key 后图生图自动切换 doubao-seedream-5-0-pro-260628",
                    },
                    "size": {
                        "type": "string",
                        "enum": ["1K", "2K", "4K"],
                        "description": "图片尺寸。不指定则使用风格推荐尺寸（通常 2K）",
                    },
                    "output_format": {
                        "type": "string",
                        "enum": ["png", "jpeg", "webp"],
                        "description": "输出格式。默认: png",
                    },
                    "composition": {
                        "type": "string",
                        "enum": list(COMPOSITION_PRESETS.keys()),
                        "description": "构图预设: portrait(人物特写), close_up(面部大特写), upper_body(半身), full_body(全身), landscape(风景), square(正方形)",
                    },
                    "lighting": {
                        "type": "string",
                        "enum": list(LIGHTING_PRESETS.keys()),
                        "description": "光线预设: studio(工作室灯光), cinematic(电影级光影), golden_hour(黄金时刻), neon(霓虹灯), moonlight(月光), backlight(逆光)",
                    },
                    "custom_suffix": {
                        "type": "string",
                        "description": "自定义风格后缀，追加到提示词末尾。用于添加个性化风格描述",
                    },
                    "quality_boost": {
                        "type": "boolean",
                        "description": "是否添加质量增强词（杰作、最高画质等）。默认: true",
                        "default": True,
                    },
                    "watermark": {
                        "type": "boolean",
                        "description": "是否添加水印(仅ARK)。默认: false",
                        "default": False,
                    },
                    "provider": {
                        "type": "string",
                        "enum": PROVIDER_LIST,
                        "description": "生成 Provider: ark(火山方舟 doubao-seedream, 支持组图) 或 agnes(Agnes Image 2.1 Flash, 支持ratio宽高比)。默认: ark",
                        "default": PROVIDER_ARK,
                    },
                    "ratio": {
                        "type": "string",
                        "enum": list(AGNES_RATIO_PRESETS.keys()),
                        "description": "宽高比(仅Agnes): 1:1 / 3:4 / 4:3 / 16:9 / 9:16 / 2:3 / 3:2 / 21:9",
                    },
                },
                "required": ["user_prompt"],
            },
        },
        {
            "name": "generate_sequence",
            "description": (
                "生成一组内容关联的图片（组图），sequential_image_generation 设为 auto。\n"
                "支持三种模式：\n"
                "- 文生组图: 无参考图，文本提示词 -> 一组关联图片（最多 15 张）\n"
                "- 单图生组图: 1张参考图 + 文本 -> 一组关联图片（最多 14 张）\n"
                "- 多图生组图: 2-14张参考图 + 文本 -> 一组关联图片（参考图数+生成数 ≤ 15）\n"
                "适合创作连环画、故事板、角色多角度展示等需要内容关联的场景。"
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "user_prompt": {
                        "type": "string",
                        "description": "描述组图内容，例如：生成3张女孩和奶牛玩偶在游乐园开心地坐过山车的图片，涵盖早晨、中午、晚上",
                    },
                    "max_images": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 15,
                        "default": 3,
                        "description": "组图最大生成数量。有参考图时，参考图数+生成数不能超过15",
                    },
                    "style_id": {"type": "string", "default": "cg_thick_paint"},
                    "reference_images": {
                        "description": "参考图片。单个 URL/路径 或 列表(2-14张)。不传则为文生组图。",
                        "oneOf": [
                            {"type": "string"},
                            {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 14},
                        ],
                    },
                    "model": {
                        "type": "string",
                        "description": "覆盖默认模型。通常无需设置: 组图默认使用 doubao-seedream-5.0-lite（Agent Plan），配置标准 API Key 后自动切换 doubao-seedream-5-0-pro-260628",
                    },
                    "size": {"type": "string", "enum": ["1K", "2K", "4K"]},
                    "output_format": {"type": "string", "enum": ["png", "jpeg", "webp"]},
                    "composition": {"type": "string"},
                    "lighting": {"type": "string"},
                    "custom_suffix": {"type": "string"},
                    "quality_boost": {"type": "boolean", "default": True},
                    "watermark": {"type": "boolean", "default": False},
                },
                "required": ["user_prompt"],
            },
        },
        {
            "name": "generate_batch",
            "description": "批量生成多张独立的二次元美图（相同提示词和风格，多次独立调用）。适合需要从多张图中挑选最佳结果的场景。注意：与 generate_sequence 不同，batch 生成的图片之间没有内容关联性。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "user_prompt": {"type": "string", "description": "用户提示词"},
                    "style_id": {"type": "string", "default": "cg_thick_paint"},
                    "count": {"type": "integer", "minimum": 1, "maximum": 10, "default": 4, "description": "生成数量"},
                    "reference_images": {
                        "description": "参考图片（可选）。单个 URL/路径 或 列表。",
                        "oneOf": [
                            {"type": "string"},
                            {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 14},
                        ],
                    },
                    "size": {"type": "string", "enum": ["1K", "2K", "4K"]},
                    "output_format": {"type": "string", "enum": ["png", "jpeg", "webp"]},
                    "composition": {"type": "string"},
                    "lighting": {"type": "string"},
                    "custom_suffix": {"type": "string"},
                    "quality_boost": {"type": "boolean", "default": True},
                },
                "required": ["user_prompt"],
            },
        },
        {
            "name": "generate_with_profile",
            "description": (
                "使用风格配置文件生成图片，确保多张图片之间的风格一致性。"
                "先调用 create_style_profile 创建配置文件，然后用本工具生成图片。"
                "适合创作系列作品、角色设定集等需要统一风格的场景。"
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "user_prompt": {"type": "string", "description": "用户提示词"},
                    "style_profile": {
                        "type": "object",
                        "description": "风格配置文件 JSON，由 create_style_profile 生成",
                    },
                    "reference_images": {
                        "description": "参考图片（可选）。单个 URL/路径 或 列表。",
                        "oneOf": [
                            {"type": "string"},
                            {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 14},
                        ],
                    },
                    "size": {"type": "string", "enum": ["1K", "2K", "4K"]},
                    "output_format": {"type": "string", "enum": ["png", "jpeg", "webp"]},
                },
                "required": ["user_prompt", "style_profile"],
            },
        },
        {
            "name": "list_styles",
            "description": "列出所有可用的二次元/CG 风格预设。返回风格 ID、名称、描述、分类和标签。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "category": {
                        "type": "string",
                        "description": "按分类筛选: CG数字绘画 / 动漫风格 / 艺术质感 / 场景氛围 / 特殊风格",
                    },
                },
            },
        },
        {
            "name": "get_style_detail",
            "description": "获取指定风格预设的详细信息，包括完整的提示词后缀。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "style_id": {"type": "string", "description": "风格 ID"},
                },
                "required": ["style_id"],
            },
        },
        {
            "name": "list_compositions",
            "description": "列出所有可用的构图预设。",
            "inputSchema": {"type": "object", "properties": {}},
        },
        {
            "name": "list_lightings",
            "description": "列出所有可用的光线预设。",
            "inputSchema": {"type": "object", "properties": {}},
        },
        {
            "name": "list_providers",
            "description": "列出所有可用的图片生成 Provider（ark / agnes）及其功能特性。",
            "inputSchema": {"type": "object", "properties": {}},
        },
        {
            "name": "list_ratios",
            "description": "列出 Agnes Image 2.1 Flash 支持的宽高比预设。",
            "inputSchema": {"type": "object", "properties": {}},
        },
        {
            "name": "create_style_profile",
            "description": (
                "创建风格配置文件，用于保持多张图片的风格一致性。"
                "将风格 ID、构图、光线、自定义后缀等参数打包为一个可复用的配置文件。"
                "生成后可用 generate_with_profile 工具反复使用此配置。"
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "配置文件名称，例如：我的赛博朋克系列"},
                    "style_id": {"type": "string", "default": "cg_thick_paint"},
                    "composition": {"type": "string"},
                    "lighting": {"type": "string"},
                    "custom_suffix": {"type": "string", "description": "自定义风格后缀"},
                    "quality_boost": {"type": "boolean", "default": True},
                },
            },
        },
        {
            "name": "preview_prompt",
            "description": "预览组合后的完整提示词（不实际生成图片）。用于调试和确认提示词效果。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "user_prompt": {"type": "string"},
                    "style_id": {"type": "string", "default": "cg_thick_paint"},
                    "composition": {"type": "string"},
                    "lighting": {"type": "string"},
                    "custom_suffix": {"type": "string"},
                    "quality_boost": {"type": "boolean", "default": True},
                },
                "required": ["user_prompt"],
            },
        },
        {
            "name": "get_history",
            "description": "获取最近的图片生成历史记录。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20},
                },
            },
        },
        {
            "name": "get_image_info",
            "description": "根据生成 ID 获取指定图片的详细信息。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "gen_id": {"type": "string", "description": "生成记录 ID"},
                },
                "required": ["gen_id"],
            },
        },
    ]


# ==================== Tool 执行 ====================


def execute_tool(name: str, arguments: dict) -> str:
    try:
        if name == "generate_anime_image":
            config.validate()
            gen = get_generator()
            result = gen.generate(
                user_prompt=arguments["user_prompt"],
                style_id=arguments.get("style_id", "cg_thick_paint"),
                size=arguments.get("size"),
                output_format=arguments.get("output_format"),
                composition=arguments.get("composition"),
                lighting=arguments.get("lighting"),
                custom_suffix=arguments.get("custom_suffix", ""),
                quality_boost=arguments.get("quality_boost", True),
                watermark=arguments.get("watermark"),
                reference_images=arguments.get("reference_images"),
                model=arguments.get("model"),
                provider=arguments.get("provider", PROVIDER_ARK),
                ratio=arguments.get("ratio"),
            )
            return _json(result.to_dict())

        elif name == "generate_sequence":
            config.validate()
            gen = get_generator()
            results = gen.generate_sequence(
                user_prompt=arguments["user_prompt"],
                style_id=arguments.get("style_id", "cg_thick_paint"),
                max_images=arguments.get("max_images", 3),
                size=arguments.get("size"),
                output_format=arguments.get("output_format"),
                composition=arguments.get("composition"),
                lighting=arguments.get("lighting"),
                custom_suffix=arguments.get("custom_suffix", ""),
                quality_boost=arguments.get("quality_boost", True),
                watermark=arguments.get("watermark"),
                reference_images=arguments.get("reference_images"),
                model=arguments.get("model"),
            )
            return _json({
                "sequence_id": results[0].sequence_id if results else None,
                "total": len(results),
                "results": [r.to_dict() for r in results],
            })

        elif name == "generate_batch":
            config.validate()
            gen = get_generator()
            results = gen.generate_batch(
                user_prompt=arguments["user_prompt"],
                style_id=arguments.get("style_id", "cg_thick_paint"),
                count=arguments.get("count", 4),
                size=arguments.get("size"),
                output_format=arguments.get("output_format"),
                composition=arguments.get("composition"),
                lighting=arguments.get("lighting"),
                custom_suffix=arguments.get("custom_suffix", ""),
                quality_boost=arguments.get("quality_boost", True),
                reference_images=arguments.get("reference_images"),
                provider=arguments.get("provider", PROVIDER_ARK),
                ratio=arguments.get("ratio"),
            )
            return _json({"results": [r.to_dict() for r in results], "total": len(results)})

        elif name == "generate_with_profile":
            config.validate()
            gen = get_generator()
            result = gen.generate_with_profile(
                user_prompt=arguments["user_prompt"],
                style_profile=arguments["style_profile"],
                size=arguments.get("size"),
                output_format=arguments.get("output_format"),
                reference_images=arguments.get("reference_images"),
                provider=arguments.get("provider", PROVIDER_ARK),
                ratio=arguments.get("ratio"),
            )
            return _json(result.to_dict())

        elif name == "list_styles":
            return _json(list_styles(arguments.get("category")))

        elif name == "get_style_detail":
            style = get_style(arguments["style_id"])
            if not style:
                return _json({"error": f"风格 '{arguments['style_id']}' 不存在"})
            return _json({
                "id": style.id,
                "name": style.name,
                "description": style.description,
                "category": style.category.value,
                "tags": style.tags,
                "recommended_size": style.recommended_size,
                "example_prompt": style.example_prompt,
                "prompt_suffix": style.prompt_suffix,
            })

        elif name == "list_compositions":
            return _json(COMPOSITION_PRESETS)

        elif name == "list_lightings":
            return _json(LIGHTING_PRESETS)

        elif name == "list_providers":
            providers = []
            if config.AGENT_API_KEY or config.ARK_API_KEY:
                providers.append({
                    "id": PROVIDER_ARK,
                    "name": "火山方舟 ARK (doubao-seedream)",
                    "features": ["文生图", "图生图", "多图生图", "组图生成"],
                    "sizes": ["1K", "2K", "4K"],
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
            return _json({"providers": providers})

        elif name == "list_ratios":
            return _json(AGNES_RATIO_PRESETS)

        elif name == "create_style_profile":
            profile = PromptBuilder.create_style_profile(
                style_id=arguments.get("style_id", "cg_thick_paint"),
                composition=arguments.get("composition"),
                lighting=arguments.get("lighting"),
                custom_suffix=arguments.get("custom_suffix", ""),
                quality_boost=arguments.get("quality_boost", True),
                name=arguments.get("name", ""),
            )
            return _json({
                "profile": profile,
                "usage": "将此 profile 传入 generate_with_profile 工具的 style_profile 参数即可保持风格一致",
            })

        elif name == "preview_prompt":
            full_prompt = PromptBuilder.build(
                user_prompt=arguments["user_prompt"],
                style_id=arguments.get("style_id", "cg_thick_paint"),
                composition=arguments.get("composition"),
                lighting=arguments.get("lighting"),
                custom_suffix=arguments.get("custom_suffix", ""),
                quality_boost=arguments.get("quality_boost", True),
            )
            return _json({"full_prompt": full_prompt})

        elif name == "get_history":
            gen = get_generator()
            return _json(gen.get_history(limit=arguments.get("limit", 20)))

        elif name == "get_image_info":
            gen = get_generator()
            item = gen.get_by_id(arguments["gen_id"])
            if not item:
                return _json({"error": "记录不存在"})
            return _json(item)

        else:
            return _json({"error": f"未知工具: {name}"})

    except Exception as e:
        return _json({"error": str(e)})


def _json(data) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


# ==================== MCP 协议 (JSON-RPC 2.0 over stdio) ====================


def make_response(msg_id, result):
    return json.dumps({"jsonrpc": "2.0", "id": msg_id, "result": result})


def make_error(msg_id, code, message, data=None):
    err = {"code": code, "message": message}
    if data:
        err["data"] = data
    return json.dumps({"jsonrpc": "2.0", "id": msg_id, "error": err})


def handle_initialize(msg_id, params):
    return make_response(msg_id, {
        "protocolVersion": PROTOCOL_VERSION,
        "capabilities": {
            "tools": {},
        },
        "serverInfo": {
            "name": SERVER_NAME,
            "version": SERVER_VERSION,
        },
    })


def handle_tools_list(msg_id, params):
    return make_response(msg_id, {"tools": get_tools()})


def handle_tools_call(msg_id, params):
    name = params.get("name", "")
    arguments = params.get("arguments", {})

    result_text = execute_tool(name, arguments)

    return make_response(msg_id, {
        "content": [
            {"type": "text", "text": result_text}
        ]
    })


def process_message(line: str) -> str | None:
    try:
        msg = json.loads(line)
    except json.JSONDecodeError:
        return None

    msg_id = msg.get("id")
    method = msg.get("method")
    params = msg.get("params", {})

    if method == "initialize":
        return handle_initialize(msg_id, params)
    elif method == "notifications/initialized":
        return None
    elif method == "tools/list":
        return handle_tools_list(msg_id, params)
    elif method == "tools/call":
        return handle_tools_call(msg_id, params)
    elif method == "ping":
        return make_response(msg_id, {})
    else:
        if msg_id is not None:
            return make_error(msg_id, -32601, f"Method not found: {method}")
        return None


async def main():
    config.ensure_dirs()

    print(f"[{SERVER_NAME}] MCP 服务器已启动 v{SERVER_VERSION}", file=sys.stderr)
    if config.has_standard_api():
        print(f"  文生图模型: {config.IMAGE_MODEL} (Agent Plan)", file=sys.stderr)
        print(f"  图生图/组图模型: {config.IMAGE_MODEL_I2I} (标准 API)", file=sys.stderr)
    else:
        print(f"  文生图/图生图/组图模型: {config.IMAGE_MODEL} (Agent Plan, 支持全部功能)", file=sys.stderr)
    print(f"  风格预设: 16 种", file=sys.stderr)
    print(f"  工具数量: 14 个 (含图生图、组图生成)", file=sys.stderr)
    print(f"  输出目录: {config.OUTPUT_DIR.absolute()}", file=sys.stderr)
    print(f"  协议版本: {PROTOCOL_VERSION}", file=sys.stderr)

    loop = asyncio.get_event_loop()

    while True:
        try:
            line = await loop.run_in_executor(None, sys.stdin.readline)
            if not line:
                break

            line = line.strip()
            if not line:
                continue

            response = process_message(line)
            if response:
                sys.stdout.write(response + "\n")
                sys.stdout.flush()

        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"[ERROR] {e}", file=sys.stderr)


if __name__ == "__main__":
    asyncio.run(main())
