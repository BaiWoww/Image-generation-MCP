"""
二次元美图提示词引擎
====================
内置 16 种高质量二次元/CG 风格预设，支持风格一致性管理。
每种预设包含精心调优的提示词后缀，参考 CG 画师作品风格与高质量动漫美学。
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class StyleCategory(str, Enum):
    CG = "CG数字绘画"
    ANIME = "动漫风格"
    ARTISTIC = "艺术质感"
    SCENE = "场景氛围"
    SPECIAL = "特殊风格"


@dataclass
class StylePreset:
    id: str
    name: str
    description: str
    category: StyleCategory
    prompt_suffix: str
    recommended_size: str = "2K"
    tags: list[str] = field(default_factory=list)
    example_prompt: str = ""


QUALITY_BOOSTER = "杰作，最高画质，超精细细节，专业插画级别，高动态范围，4K高清"

COMPOSITION_PRESETS = {
    "portrait": "人物特写构图，浅景深，焦点锐利，工作室灯光",
    "close_up": "面部大特写，精细五官刻画，眼神细节丰富，柔和打光",
    "upper_body": "半身构图，姿态优雅，服装细节丰富，背景虚化",
    "full_body": "全身构图，动态姿势，环境互动，广角透视",
    "landscape": "风景构图，大气透视，层次分明，史诗感",
    "square": "正方形构图，居中对称，视觉平衡",
}

LIGHTING_PRESETS = {
    "studio": "工作室灯光，柔和均匀照明，专业打光",
    "cinematic": "电影级光影，侧光塑造体积感，明暗对比强烈",
    "golden_hour": "黄金时刻光线，温暖逆光，柔和光晕",
    "neon": "霓虹灯光，赛博朋克氛围，彩色光反射",
    "moonlight": "月光照明，冷色调，静谧夜晚氛围",
    "backlight": "逆光剪影，光晕轮廓，梦幻效果",
}

# Agnes Image 2.1 Flash 宽高比预设
AGNES_RATIO_PRESETS = {
    "1:1": "正方形 1:1",
    "3:4": "竖向 3:4",
    "4:3": "横向 4:3",
    "16:9": "宽屏 16:9",
    "9:16": "竖屏 9:16",
    "2:3": "竖向 2:3",
    "3:2": "横向 3:2",
    "21:9": "超宽 21:9",
}

# Agnes 支持的尺寸档位（比 ARK 多 3K）
AGNES_SIZE_PRESETS = ["1K", "2K", "3K", "4K"]

# 图片生成 Provider
PROVIDER_ARK = "ark"
PROVIDER_AGNES = "agnes"
PROVIDER_LIST = [PROVIDER_ARK, PROVIDER_AGNES]


STYLE_PRESETS: dict[str, StylePreset] = {
    "cg_thick_paint": StylePreset(
        id="cg_thick_paint",
        name="CG厚涂",
        description="专业CG数字绘画，厚涂笔触，体积光，色彩层次丰富，参考顶级CG画师作品风格",
        category=StyleCategory.CG,
        prompt_suffix="CG插画风格，厚涂质感，笔触细腻有力，体积光塑造立体感，色彩层次丰富，光影对比强烈，专业数字绘画，类似ArtStation顶级作品质感",
        recommended_size="2K",
        tags=["厚涂", "CG", "专业", "高细节"],
        example_prompt="一位银发少女站在星空下，手持发光的法杖",
    ),
    "watercolor_dream": StylePreset(
        id="watercolor_dream",
        name="唯美水彩",
        description="水彩动漫风格，柔和粉彩色调，梦幻氛围，空灵光影",
        category=StyleCategory.ARTISTIC,
        prompt_suffix="水彩画风格，柔和的粉彩色调，细腻透明的水彩笔触，梦幻空灵的氛围，轻盈的色彩晕染，温润的光影，动漫插画美学",
        recommended_size="2K",
        tags=["水彩", "梦幻", "柔和", "唯美"],
        example_prompt="樱花树下读书的少女，花瓣随风飘落",
    ),
    "cyberpunk_neon": StylePreset(
        id="cyberpunk_neon",
        name="赛博朋克",
        description="赛博朋克风格，霓虹灯光，未来都市，高对比度色彩",
        category=StyleCategory.SCENE,
        prompt_suffix="赛博朋克风格，霓虹灯光闪烁，未来都市背景，高对比度色彩，赛博质感的光影反射，暗色调氛围中点缀鲜艳霓虹色，科幻数字艺术",
        recommended_size="2K",
        tags=["赛博朋克", "霓虹", "科幻", "未来"],
        example_prompt="身穿机甲的少女站在雨夜霓虹街头",
    ),
    "fantasy_epic": StylePreset(
        id="fantasy_epic",
        name="幻想史诗CG",
        description="幻想CG风格，魔法氛围，史诗构图，电影级光影",
        category=StyleCategory.CG,
        prompt_suffix="幻想CG插画风格，史诗级构图，魔法粒子光效，华丽的装饰细节，电影级光影渲染，气势恢宏的场景设计，类似魔兽世界/最终幻想概念艺术风格",
        recommended_size="2K",
        tags=["幻想", "史诗", "魔法", "CG"],
        example_prompt="龙骑士在火山口前拔剑，身后是巨大的红龙",
    ),
    "anime_fresh": StylePreset(
        id="anime_fresh",
        name="日系清新",
        description="日系动漫清新风格，柔和光线，干净线条，日常感",
        category=StyleCategory.ANIME,
        prompt_suffix="日系动漫风格，清新明快的色调，柔和的自然光，干净利落的线条，日常生活的温暖氛围，类似京都动画的细腻画风，精致的背景描绘",
        recommended_size="2K",
        tags=["日系", "清新", "日常", "柔和"],
        example_prompt="穿着校服的少女在放学路上的坡道上回眸微笑",
    ),
    "dark_gothic": StylePreset(
        id="dark_gothic",
        name="暗黑哥特",
        description="哥特暗黑风格，阴郁氛围，华丽装饰，维多利亚美学",
        category=StyleCategory.SPECIAL,
        prompt_suffix="哥特暗黑风格，阴郁深沉的氛围，华丽的哥特装饰元素，深色系配色点缀暗红与紫色，维多利亚时期美学，复杂的蕾丝与金属细节，神秘的光影",
        recommended_size="2K",
        tags=["哥特", "暗黑", "华丽", "神秘"],
        example_prompt="身穿哥特裙装的少女坐在废弃教堂的彩色玻璃窗前",
    ),
    "oil_classical": StylePreset(
        id="oil_classical",
        name="古典油画",
        description="油画质感，古典构图，丰富肌理，温暖的色调",
        category=StyleCategory.ARTISTIC,
        prompt_suffix="油画风格，丰富的颜料肌理，古典构图美学，温暖醇厚的色调，细腻的笔触过渡，伦勃朗式光影，美术馆收藏级别的绘画质感",
        recommended_size="2K",
        tags=["油画", "古典", "肌理", "艺术"],
        example_prompt="身着维多利亚裙装的少女在花园中撑伞",
    ),
    "shinkai_style": StylePreset(
        id="shinkai_style",
        name="新海诚光影",
        description="新海诚式光影风格，极致云层细节，逆光美感，情感丰富的天空",
        category=StyleCategory.ANIME,
        prompt_suffix="新海诚风格的光影表现，极致细腻的云层与天空描绘，逆光剪影美学，饱和而通透的色彩，镜头光晕效果，充满情感张力的画面氛围，超写实背景与动漫人物的完美融合",
        recommended_size="2K",
        tags=["新海诚", "光影", "天空", "情感"],
        example_prompt="少年和少女在黄昏的天台上并肩而坐，远处是火烧云",
    ),
    "concept_art": StylePreset(
        id="concept_art",
        name="概念艺术",
        description="游戏/电影概念艺术风格，大气场景，专业设计感",
        category=StyleCategory.CG,
        prompt_suffix="概念艺术风格，游戏/电影级场景设计，大气磅礴的构图，专业的设计感，丰富的环境细节，层次分明的空间纵深，类似暴雪/Riot Games概念画风格",
        recommended_size="2K",
        tags=["概念艺术", "场景", "游戏", "电影"],
        example_prompt="悬浮在云海之上的古代遗迹城市",
    ),
    "chinese_guochao": StylePreset(
        id="chinese_guochao",
        name="古风国潮",
        description="中国传统美学与现代设计融合，国潮风格，东方韵味",
        category=StyleCategory.SPECIAL,
        prompt_suffix="国潮古风风格，中国传统美学元素，水墨与工笔结合的现代演绎，东方韵味的色彩搭配，祥云纹样与古典装饰，敦煌配色灵感，精致的中国风插画",
        recommended_size="2K",
        tags=["国潮", "古风", "东方", "传统"],
        example_prompt="身着汉服的少女执扇立于荷花池畔，仙鹤飞过",
    ),
    "cel_shading": StylePreset(
        id="cel_shading",
        name="赛璐璐动画",
        description="经典赛璐璐动画风格，干净色块，锐利阴影线，复古动漫感",
        category=StyleCategory.ANIME,
        prompt_suffix="赛璐璐动画风格，干净利落的色块上色，锐利的阴影分界线，经典的90年代动漫质感，鲜明的色彩对比，手绘动画帧的美感，复古而精致",
        recommended_size="2K",
        tags=["赛璐璐", "复古", "动画", "经典"],
        example_prompt="长发少女在海边奔跑，裙摆飞扬，阳光灿烂",
    ),
    "pastel_soft": StylePreset(
        id="pastel_soft",
        name="粉彩柔光",
        description="粉彩柔和风格，低饱和度，梦幻滤镜感，治愈系",
        category=StyleCategory.ARTISTIC,
        prompt_suffix="粉彩柔光风格，低饱和度的柔和色调，梦幻般的柔焦滤镜效果，治愈系插画风，轻盈通透的画面质感，温柔的渐变色彩，如同梦境般美好",
        recommended_size="2K",
        tags=["粉彩", "柔和", "治愈", "梦幻"],
        example_prompt="少女抱着猫咪坐在窗边，午后阳光洒入",
    ),
    "dark_fantasy": StylePreset(
        id="dark_fantasy",
        name="暗黑幻想",
        description="暗黑幻想风格，冷色调，破碎美感，末日氛围",
        category=StyleCategory.CG,
        prompt_suffix="暗黑幻想风格，冷峻的色调，破碎而美丽的美学，末日废墟氛围，诡谲的光影，黑魂/艾尔登法环式的概念画风格，沉重而精致的画面",
        recommended_size="2K",
        tags=["暗黑", "幻想", "冷峻", "末日"],
        example_prompt="身穿黑色铠甲的骑士独自站在崩塌的王座大厅中",
    ),
    "chibi_cute": StylePreset(
        id="chibi_cute",
        name="Q版萌系",
        description="Q版可爱风格，大头小身比例，圆润线条，萌系配色",
        category=StyleCategory.ANIME,
        prompt_suffix="Q版萌系风格，可爱的大头小身比例，圆润柔和的线条，明快活泼的色彩搭配，治愈系萌系插画，表情生动可爱，充满童趣的画面感",
        recommended_size="1K",
        tags=["Q版", "可爱", "萌系", "治愈"],
        example_prompt="Q版少女抱着比自己还大的奶茶杯开心地喝着",
    ),
    "ukiyo_modern": StylePreset(
        id="ukiyo_modern",
        name="浮世绘现代",
        description="浮世绘与现代插画的融合，平面化构图，传统纹样",
        category=StyleCategory.ARTISTIC,
        prompt_suffix="浮世绘风格与现代插画融合，平面化构图美学，传统的波浪与云纹元素，鲜明的色块对比，浮世绘式的线条勾勒，葛饰北斋式的构图灵感与现代色彩的碰撞",
        recommended_size="2K",
        tags=["浮世绘", "平面", "传统", "现代"],
        example_prompt="少女身穿和服站在巨大的波浪前，发型飘逸",
    ),
    "studio_portrait": StylePreset(
        id="studio_portrait",
        name="影棚肖像",
        description="专业影棚肖像风格，精确打光，时尚杂志质感",
        category=StyleCategory.CG,
        prompt_suffix="专业影棚肖像风格，精确的工作室灯光设计，时尚杂志封面美学，中画幅相机的画质质感，浅景深虚化，锐利的焦点，Vogue杂志级别的肖像摄影风格",
        recommended_size="2K",
        tags=["肖像", "影棚", "时尚", "专业"],
        example_prompt="模特眼神犀利，头戴雕塑感帽子，色彩拼接丰富",
    ),
}


def list_styles(category: Optional[str] = None) -> list[dict]:
    result = []
    for style in STYLE_PRESETS.values():
        if category and style.category.value != category:
            continue
        result.append({
            "id": style.id,
            "name": style.name,
            "description": style.description,
            "category": style.category.value,
            "tags": style.tags,
            "recommended_size": style.recommended_size,
            "example_prompt": style.example_prompt,
        })
    return result


def get_style(style_id: str) -> Optional[StylePreset]:
    return STYLE_PRESETS.get(style_id)


def list_categories() -> list[str]:
    return [c.value for c in StyleCategory]


class PromptBuilder:
    """提示词构建器：组合用户提示词、风格预设、构图、光线与质量增强"""

    @staticmethod
    def build(
        user_prompt: str,
        style_id: str = "cg_thick_paint",
        composition: Optional[str] = None,
        lighting: Optional[str] = None,
        custom_suffix: str = "",
        quality_boost: bool = True,
    ) -> str:
        parts: list[str] = []

        user_prompt = user_prompt.strip()
        if not user_prompt:
            raise ValueError("用户提示词不能为空")

        parts.append(user_prompt)

        style = get_style(style_id)
        if style:
            parts.append(style.prompt_suffix)

        if composition and composition in COMPOSITION_PRESETS:
            parts.append(COMPOSITION_PRESETS[composition])

        if lighting and lighting in LIGHTING_PRESETS:
            parts.append(LIGHTING_PRESETS[lighting])

        custom_suffix = custom_suffix.strip()
        if custom_suffix:
            parts.append(custom_suffix)

        if quality_boost:
            parts.append(QUALITY_BOOSTER)

        return "，".join(parts)

    @staticmethod
    def build_with_profile(
        user_prompt: str,
        style_profile: dict,
    ) -> str:
        """使用保存的风格配置文件构建提示词，确保风格一致性"""
        return PromptBuilder.build(
            user_prompt=user_prompt,
            style_id=style_profile.get("style_id", "cg_thick_paint"),
            composition=style_profile.get("composition"),
            lighting=style_profile.get("lighting"),
            custom_suffix=style_profile.get("custom_suffix", ""),
            quality_boost=style_profile.get("quality_boost", True),
        )

    @staticmethod
    def create_style_profile(
        style_id: str,
        composition: Optional[str] = None,
        lighting: Optional[str] = None,
        custom_suffix: str = "",
        quality_boost: bool = True,
        name: str = "",
    ) -> dict:
        """创建可复用的风格配置文件，用于保持多张图片的风格一致性"""
        style = get_style(style_id)
        return {
            "name": name or f"{style.name}风格" if style else "自定义风格",
            "style_id": style_id,
            "composition": composition,
            "lighting": lighting,
            "custom_suffix": custom_suffix,
            "quality_boost": quality_boost,
        }
