"""Built-in creative resource manifests for the local catalog."""

from .schemas import CatalogResponse, PresetManifest, ProductionRecipeManifest, TemplateManifest


BUILT_IN_TEMPLATES = [
    TemplateManifest(
        id="character_portrait",
        name="Character Portrait",
        description="A focused portrait that keeps the character identity central.",
        category="Portrait",
        tags=["identity", "portrait", "starter"],
        supported_inputs=["character", "prompt", "look", "outfit"],
        example_path="resources/catalog/templates/character-portrait/example.svg",
        thumbnail_path="resources/catalog/templates/character-portrait/thumbnail.svg",
        favourite=True,
    ),
    TemplateManifest(
        id="editorial_portrait",
        name="Editorial Portrait",
        description="A styled portrait for fashion, campaign and magazine direction.",
        category="Portrait",
        tags=["editorial", "fashion", "portrait"],
        supported_inputs=["character", "prompt", "look", "outfit"],
        example_path="resources/catalog/templates/editorial-portrait/example.svg",
        thumbnail_path="resources/catalog/templates/editorial-portrait/thumbnail.svg",
    ),
    TemplateManifest(
        id="full_body",
        name="Full Body",
        description="A full-length character view with space for pose and wardrobe.",
        category="Character Design",
        tags=["full-body", "pose", "wardrobe"],
        supported_inputs=["character", "prompt", "look", "outfit"],
        example_path="resources/catalog/templates/full-body/example.svg",
        thumbnail_path="resources/catalog/templates/full-body/thumbnail.svg",
    ),
    TemplateManifest(
        id="character_scene",
        name="Character Scene",
        description="Place the character in a described environment or moment.",
        category="Cinematic",
        tags=["scene", "environment", "story"],
        supported_inputs=["character", "prompt", "look", "outfit"],
        example_path="resources/catalog/templates/character-scene/example.svg",
        thumbnail_path="resources/catalog/templates/character-scene/thumbnail.svg",
    ),
    TemplateManifest(
        id="expression_set",
        name="Expression Set",
        description="Explore a compact set of expressions for one consistent identity.",
        category="Character Design",
        tags=["expressions", "sheet", "identity"],
        supported_inputs=["character", "prompt", "look"],
        example_path="resources/catalog/templates/expression-set/example.svg",
        thumbnail_path="resources/catalog/templates/expression-set/thumbnail.svg",
    ),
    TemplateManifest(
        id="character_sheet",
        name="Character Sheet",
        description="Collect front, profile and supporting views into one reference sheet.",
        category="Character Design",
        tags=["reference", "sheet", "turnaround"],
        supported_inputs=["character", "prompt", "look", "outfit"],
        example_path="resources/catalog/templates/character-sheet/example.svg",
        thumbnail_path="resources/catalog/templates/character-sheet/thumbnail.svg",
    ),
    TemplateManifest(
        id="image_variation",
        name="Image Variation",
        description="Create a controlled new version while preserving the important visual identity of a reference.",
        category="Image Editing",
        tags=["variation", "reference", "edit"],
        supported_inputs=["character", "reference", "prompt", "look", "outfit"],
        example_path="resources/catalog/templates/image-variation/example.svg",
        thumbnail_path="resources/catalog/templates/image-variation/thumbnail.svg",
    ),
]


BUILT_IN_RECIPES = [
    ProductionRecipeManifest(
        id="full_body",
        name="Full Body",
        description="A production-ready full-length character image with visible wardrobe, pose and feet in frame.",
        category="Character Production",
        template_id="full_body",
        supported_inputs=["character", "reference", "look", "outfit", "prompt"],
        default_aspect_ratio="3:4",
        default_quality_profile="high",
        preset_ids=["composition_full_body"],
        tags=["full-body", "wardrobe", "pose", "production"],
    ),
    ProductionRecipeManifest(
        id="character_scene",
        name="Character Scene",
        description="A production-ready character image grounded in a coherent environment, moment and camera composition.",
        category="Character Production",
        template_id="character_scene",
        supported_inputs=["character", "reference", "look", "outfit", "prompt"],
        default_aspect_ratio="16:9",
        default_quality_profile="high",
        preset_ids=["camera_wide_cinematic"],
        tags=["scene", "environment", "cinematic", "production"],
    ),
    ProductionRecipeManifest(
        id="expression_set",
        name="Expression Set",
        description="A production-ready identity sheet with several clear expressions under consistent framing and lighting.",
        category="Character Production",
        template_id="expression_set",
        supported_inputs=["character", "reference", "look", "prompt"],
        default_aspect_ratio="4:3",
        default_quality_profile="high",
        preset_ids=["composition_head_shoulders"],
        tags=["expressions", "identity", "sheet", "production"],
    ),
    ProductionRecipeManifest(
        id="character_sheet",
        name="Character Sheet",
        description="A production-ready reference sheet with front, profile and three-quarter views under consistent framing and lighting.",
        category="Character Production",
        template_id="character_sheet",
        supported_inputs=["character", "reference", "look", "outfit", "prompt"],
        default_aspect_ratio="4:3",
        default_quality_profile="high",
        preset_ids=["camera_50mm"],
        tags=["reference", "sheet", "turnaround", "production"],
    ),
    ProductionRecipeManifest(
        id="image_variation",
        name="Image Variation",
        description="A production-ready controlled variation that preserves the important identity, composition and reference details.",
        category="Character Production",
        template_id="image_variation",
        supported_inputs=["character", "reference", "look", "outfit", "prompt"],
        default_aspect_ratio="1:1",
        default_quality_profile="high",
        preset_ids=[],
        tags=["variation", "reference", "identity", "production"],
    ),
]

BUILT_IN_PRESETS = [
    PresetManifest(id="camera_85mm", name="85mm Portrait", description="Compressed portrait perspective with a flattering lens feel.", category="Camera", conflict_group="camera.lens", tags=["portrait", "lens"], settings={"lens": "85mm"}, favourite=True),
    PresetManifest(id="camera_50mm", name="50mm Natural", description="Balanced perspective for everyday character imagery.", category="Camera", conflict_group="camera.lens", tags=["natural", "lens"], settings={"lens": "50mm"}),
    PresetManifest(id="camera_wide_cinematic", name="Wide Cinematic", description="A wider view with room for environment and movement.", category="Camera", conflict_group="camera.lens", tags=["wide", "cinematic"], settings={"lens": "wide"}),
    PresetManifest(id="lighting_soft_window", name="Soft Window", description="Gentle directional light with an intimate studio feel.", category="Lighting", conflict_group="lighting.source", tags=["soft", "natural"], settings={"lighting": "soft_window"}, favourite=True),
    PresetManifest(id="lighting_hard_flash", name="Hard Flash", description="Direct contrast and crisp fashion-editorial edges.", category="Lighting", conflict_group="lighting.source", tags=["flash", "editorial"], settings={"lighting": "hard_flash"}),
    PresetManifest(id="lighting_golden_hour", name="Golden Hour", description="Warm low-angle light with a late-day atmosphere.", category="Lighting", conflict_group="lighting.source", tags=["warm", "outdoor"], settings={"lighting": "golden_hour"}),
    PresetManifest(id="style_90s_editorial", name="90s Editorial", description="A polished magazine treatment with nostalgic character.", category="Photography / Style", conflict_group="style.treatment", tags=["editorial", "film"], settings={"style": "90s_editorial"}),
    PresetManifest(id="style_clean_digital", name="Clean Digital", description="Crisp contemporary detail with a restrained treatment.", category="Photography / Style", conflict_group="style.treatment", tags=["clean", "digital"], settings={"style": "clean_digital"}),
    PresetManifest(id="composition_head_shoulders", name="Head and Shoulders", description="A reliable close framing for identity-focused portraits.", category="Composition", conflict_group="composition.shot", tags=["portrait", "identity"], settings={"shot": "head_and_shoulders"}, favourite=True),
    PresetManifest(id="composition_full_body", name="Full Body", description="A full-length framing that keeps wardrobe visible.", category="Composition", conflict_group="composition.shot", tags=["wardrobe", "pose"], settings={"shot": "full_body"}),
    PresetManifest(id="identity_balanced", name="Balanced Identity", description="A measured identity strength for flexible creative direction.", category="Identity", conflict_group="identity.strength", tags=["identity", "balanced"], settings={"identity_strength": "balanced"}, favourite=True),
    PresetManifest(id="identity_strong", name="Strong Identity", description="Prioritise canonical character consistency in the result.", category="Identity", conflict_group="identity.strength", tags=["identity", "strong"], settings={"identity_strength": "strong"}),
    PresetManifest(id="quality_fast", name="Fast", description="A quick preview profile for early creative iteration.", category="Quality", conflict_group="quality.profile", tags=["preview", "fast"], settings={"quality": "fast"}),
    PresetManifest(id="quality_high", name="High Quality", description="Prefer a more detailed output when the runtime supports it.", category="Quality", conflict_group="quality.profile", tags=["detail", "quality"], settings={"quality": "high"}),
]


_PRESET_DIRECTION_PREFIX = "\n\nPreset direction: "

_PRESET_PROMPT_FRAGMENTS = {
    "camera_85mm": "compressed 85mm portrait perspective",
    "camera_50mm": "natural 50mm perspective",
    "camera_wide_cinematic": "wide cinematic perspective with room for the environment",
    "lighting_soft_window": "gentle directional soft-window lighting",
    "lighting_hard_flash": "direct hard-flash contrast with crisp edges",
    "lighting_golden_hour": "warm golden-hour light",
    "style_90s_editorial": "a nostalgic 90s editorial magazine treatment",
    "style_clean_digital": "clean contemporary digital detail",
    "composition_head_shoulders": "head-and-shoulders framing centered on the identity",
    "composition_full_body": "full-body framing with wardrobe visible",
    "identity_balanced": "balanced character identity consistency",
    "identity_strong": "strong character identity consistency",
    "quality_fast": "fast preview-oriented detail",
    "quality_high": "high-detail finish",
}


def rewrite_prompt(prompt: str, presets: list[PresetManifest]) -> str:
    """Apply resolved preset direction to a prompt without duplicating it."""
    base_prompt = prompt.strip()
    if _PRESET_DIRECTION_PREFIX in base_prompt:
        base_prompt = base_prompt.split(_PRESET_DIRECTION_PREFIX, 1)[0].rstrip()

    fragments: list[str] = []
    for preset in presets:
        fragment = _PRESET_PROMPT_FRAGMENTS.get(preset.id)
        if fragment is None:
            settings = ", ".join(f"{key.replace('_', ' ')}: {value}" for key, value in preset.settings.items())
            fragment = f"{preset.name.lower()} direction" + (f" ({settings})" if settings else "")
        fragments.append(fragment)

    if not fragments:
        return base_prompt
    return base_prompt + _PRESET_DIRECTION_PREFIX + "; ".join(fragments) + "."

_RECIPE_DIRECTION_PREFIX = chr(10) + chr(10) + "Recipe direction: "
_RECIPE_PROMPT_FRAGMENTS = {
    "full_body": "full-length character framing, visible wardrobe, natural standing pose, feet in frame, balanced space around the subject",
    "character_scene": "character grounded in a coherent environment, cinematic scene composition, clear relationship between subject and setting, natural depth and atmospheric perspective",
    "expression_set": "consistent character identity across a compact expression set, several clear facial expressions, evenly arranged portrait views, consistent lighting and framing",
    "character_sheet": "character reference sheet with front, profile and three-quarter views, consistent identity, wardrobe and lighting, evenly spaced neutral presentation",
    "image_variation": "controlled visual variation that preserves the reference composition, character identity and key visual details",
}


def resolve_recipe(recipe_id: str | None) -> ProductionRecipeManifest | None:
    if recipe_id is None or not recipe_id.strip():
        return None
    recipe = next((item for item in BUILT_IN_RECIPES if item.id == recipe_id), None)
    if recipe is None:
        raise ValueError(f"Unknown production recipe '{recipe_id}'.")
    return recipe.model_copy(deep=True)


def rewrite_recipe_prompt(prompt: str, recipe: ProductionRecipeManifest | None) -> str:
    if recipe is None:
        return prompt
    base_prompt = prompt.strip()
    if _RECIPE_DIRECTION_PREFIX in base_prompt:
        base_prompt = base_prompt.split(_RECIPE_DIRECTION_PREFIX, 1)[0].rstrip()
    fragment = _RECIPE_PROMPT_FRAGMENTS.get(recipe.id, recipe.description.lower())
    return base_prompt + _RECIPE_DIRECTION_PREFIX + fragment + "."

def resolve_preset_ids(preset_ids: list[str], extra_presets: list[PresetManifest] | None = None) -> list[PresetManifest]:
    """Resolve preset selections in order; the latest choice wins per conflict group."""

    by_id = {preset.id: preset for preset in [*BUILT_IN_PRESETS, *(extra_presets or [])]}
    resolved: list[PresetManifest] = []
    group_indexes: dict[str, int] = {}
    for preset_id in preset_ids:
        preset = by_id.get(preset_id)
        if preset is None:
            raise ValueError(f"Unknown preset '{preset_id}'.")
        if preset.conflict_group is not None and preset.conflict_group in group_indexes:
            resolved[group_indexes[preset.conflict_group]] = preset
        else:
            if preset.conflict_group is not None:
                group_indexes[preset.conflict_group] = len(resolved)
            resolved.append(preset)
    return [item.model_copy(deep=True) for item in resolved]


def get_catalog(extra_presets: list[PresetManifest] | None = None) -> CatalogResponse:
    """Return a copy so request handlers cannot mutate built-in manifests."""

    return CatalogResponse(
        templates=[item.model_copy(deep=True) for item in BUILT_IN_TEMPLATES],
        presets=[item.model_copy(deep=True) for item in [*BUILT_IN_PRESETS, *(extra_presets or [])]],
        recipes=[item.model_copy(deep=True) for item in BUILT_IN_RECIPES],
    )
