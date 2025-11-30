"""
ComfyUI Custom Node - Aesthetic Persona Parser
Parses complete Aesthetic Persona JSON schema for image generation
Excludes: pose data (ControlNet handles), style info (checkpoint/LoRA handles)
Groups: face details → CSV, genital details → CSV

Author: Club Tycoon Dev
Version: 2.0.0
"""

import json
from typing import Dict, List, Tuple, Any, Optional


class AestheticPersonaParser:
    """
    Parses Aesthetic Persona JSON and outputs structured data for ComfyUI workflows.
    Face and genital details are grouped into CSV format for easy consumption.
    
    Version: 3.0.0 - Uses rich descriptions from core_aesthetic_traits, filters none values, cleans malformed negative tags
    """
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "persona_json": ("STRING", {
                    "multiline": True,
                    "default": '{"aesthetic_persona": {}}'
                }),
                "include_clothing": ("BOOLEAN", {"default": True}),
                "include_environment": ("BOOLEAN", {"default": True}),
            },
            "optional": {
                "prepend_to_prompt": ("STRING", {
                    "multiline": True,
                    "default": ""
                }),
                "append_to_prompt": ("STRING", {
                    "multiline": True,
                    "default": ""
                }),
                "camera_angle": ([
                    "from_json",
                    "eye level",
                    "low angle",
                    "high angle",
                    "dutch angle",
                    "overhead",
                    "close-up",
                    "medium shot",
                    "full body",
                    "portrait",
                    "none"
                ], {
                    "default": "from_json"
                }),
                "include_pose": ([
                    "none",
                    "from_json",
                    "standing",
                    "sitting",
                    "lying down",
                    "kneeling",
                    "crouching",
                    "leaning",
                    "arms crossed",
                    "hands on hips",
                    "arms raised",
                    "dynamic action"
                ], {
                    "default": "none"
                }),
                "negative_prompt_preset": ([
                    "minimal",
                    "light", 
                    "medium",
                    "strong",
                    "custom"
                ], {
                    "default": "light"
                }),
                "custom_negative": ("STRING", {
                    "multiline": True,
                    "default": ""
                }),
            }
        }
    
    RETURN_TYPES = ("STRING", "STRING", "STRING", "STRING", "STRING", "STRING", "STRING", "STRING", "STRING", "STRING", "INT", "STRING")
    RETURN_NAMES = (
        "positive_prompt",      # Main anatomical description (body + hair combined)
        "negative_prompt",      # What to avoid
        "face_description",     # Prompt-ready: "button nose, full lips, almond eyes"
        "face_csv",             # CSV format for processing: "nose,button\nlips,full"
        "genital_description",  # Prompt-ready: "medium labia, trimmed pubic hair"
        "genital_csv",          # CSV format for processing
        "clothing_description",
        "environment_description",
        "metadata_json",
        "debug_info",           # Full breakdown for debugging
        "age_value",            # Exact age as integer
        "age_category"          # Age category for AI generation
    )
    
    FUNCTION = "parse_persona"
    CATEGORY = "persona/parser"
    
    def __init__(self):
        """Initialize parser with feature mappings"""
        
        # Values to filter out
        self.skip_values = {"none", "n/a", "na", "null", "", "unknown"}
        
        # Face feature mappings for CSV output
        self.face_features = {
            "nose": ["straight", "button", "hawk", "roman", "snub"],
            "lips": ["thin", "full", "bow-shaped", "wide", "downturned"],
            "eye_shape": ["almond", "round", "hooded", "upturned", "downturned"],
            "eye_color": ["blue", "green", "brown", "hazel", "gray", "amber"],
            "cheekbones": ["high", "low", "prominent", "soft"],
            "jaw": ["sharp", "round", "square", "soft", "defined"],
            "chin": ["pointed", "rounded", "cleft", "receding", "prominent"],
            "eyebrows": ["thin", "thick", "arched", "straight", "bushy"],
            "eyelashes": ["short", "medium", "long", "curled"],
        }
        
        # Genital feature mappings for CSV output (female)
        self.genital_features_female = {
            "labia_majora_size": ["small", "medium", "large"],
            "labia_majora_color": ["pale", "pink", "light brown", "medium brown", "dark brown"],
            "labia_minora_size": ["small", "medium", "large", "protruding"],
            "labia_minora_color": ["pale", "pink", "light brown", "medium brown", "dark brown"],
            "clitoris_visibility": ["hidden", "subtle", "visible", "prominent"],
            "clitoris_hood": ["small", "medium", "large"],
            "vaginal_opening": ["tight", "relaxed"],
            "pubic_mound": ["flat", "slight", "rounded", "pronounced"],
            "pubic_hair_style": ["shaved", "trimmed", "short", "natural", "full", "landing strip", "triangle"],
            "pubic_hair_density": ["sparse", "medium", "dense"],
            "pubic_hair_color": ["black", "brown", "blonde", "red", "gray"],
        }
        
        # Genital feature mappings for CSV output (male)
        self.genital_features_male = {
            "penis_length": ["short", "average", "long", "very long"],
            "penis_girth": ["thin", "average", "thick", "very thick"],
            "penis_shape": ["straight", "curved up", "curved down", "curved left", "curved right", "mushroom head", "tapered"],
            "circumcision": ["uncircumcised", "circumcised", "partially circumcised"],
            "penis_veins": ["none", "subtle", "visible", "prominent"],
            "penis_color": ["pale", "pink", "light brown", "medium brown", "dark brown"],
            "head_size": ["small", "average", "large", "flared"],
            "testicles_size": ["small", "average", "large"],
            "testicles_hang": ["tight", "low-hanging", "asymmetric"],
            "testicles_hair": ["shaved", "trimmed", "natural", "dense"],
            "pubic_hair_style": ["shaved", "trimmed", "short", "natural", "full"],
            "pubic_hair_density": ["sparse", "medium", "dense"],
            "pubic_hair_color": ["black", "brown", "blonde", "red", "gray"],
        }
        
        # Body feature mappings
        self.body_mappings = {
            "build": ["petite", "slim", "athletic", "average", "curvy", "muscular", "heavyset", "plus-size"],
            "height": ["very short", "short", "average", "tall", "very tall"],
            "shoulders": ["narrow", "average", "broad"],
            "waist": ["slim", "average", "wide"],
            "hips": ["narrow", "average", "wide", "very wide"],
            "legs": ["short", "average", "long"],
            "arms": ["thin", "average", "toned", "muscular"],
        }
        
        # Breast feature mappings
        self.breast_mappings = {
            "size": ["flat", "small", "medium", "large", "very large"],
            "shape": ["round", "teardrop", "bell", "wide-set", "athletic"],
            "firmness": ["very firm", "firm", "soft", "saggy"],
            "nipple_size": ["small", "average", "large"],
            "nipple_color": ["pale", "pink", "brown", "dark"],
            "areola_size": ["small", "medium", "large"],
        }
        
        # Skin mappings
        self.skin_mappings = {
            "tone": ["porcelain", "ivory", "fair", "light", "medium", "olive", "tan", "deep", "ebony", "dark", "tanned", "pale"],
            "texture": ["smooth", "rough", "oily", "dry", "combination"],
            "sheen": ["matte", "natural", "dewy", "glossy"],
        }
        
        # Hair mappings
        self.hair_mappings = {
            "length": ["bald", "short", "medium", "long", "very long"],
            "type": ["straight", "wavy", "curly", "coily", "kinky"],
            "color": ["black", "brown", "blonde", "red", "gray", "dyed"],
            "style": ["loose", "ponytail", "bun", "braids", "updo"],
        }

    def extract_age(self, persona: Dict) -> Tuple[int, str]:
        """Extract age value and category from core_aesthetic_traits.age"""
        try:
            age_data = persona.get("aesthetic_persona", {}).get("core_aesthetic_traits", {}).get("age", {})
            
            value = age_data.get("value", 25)  # Default 25
            category = age_data.get("category", "adult")  # Default adult
            
            return value, category
        except:
            return 25, "adult"

    def should_skip(self, value: Any) -> bool:
        """Check if a value should be skipped (none, empty, etc.)"""
        if value is None:
            return True
        if isinstance(value, str):
            return value.lower().strip() in self.skip_values
        return False

    def clean_negative_tags(self, tags: List[str]) -> List[str]:
        """Clean malformed negative tags like '(avoid X:weight)' to just 'X'"""
        import re
        cleaned = []
        for tag in tags:
            tag = tag.strip()
            # Match pattern: (avoid X:weight) or (avoid X)
            match = re.match(r'\(avoid\s+(.+?)(?::\d+\.?\d*)?\)', tag, re.IGNORECASE)
            if match:
                # Extract the actual term
                term = match.group(1).strip()
                # Skip if it's a weird enum/technical term
                if 'enum' not in term.lower():
                    cleaned.append(term)
            else:
                # Keep normal tags as-is
                if tag and not self.should_skip(tag):
                    cleaned.append(tag)
        return cleaned

    def filter_pose_tags(self, tags: List[str]) -> List[str]:
        """Filter out pose-related tags when pose is overridden"""
        pose_keywords = {
            "standing", "sitting", "lying", "kneeling", "crouching", "leaning",
            "arms crossed", "hands on hips", "arms raised", "dynamic", "pose",
            "posing", "posed", "action pose", "relaxed pose", "confident pose",
            "seductive pose", "provocative pose", "elegant pose", "casual pose",
            "walking", "running", "jumping", "bending", "stretching",
            "hand on hip", "arms up", "arms down", "legs crossed", "legs spread",
            "from behind", "from front", "from side", "profile", "back view",
            "front view", "side view", "three quarter view"
        }
        
        filtered = []
        for tag in tags:
            tag_lower = tag.lower().strip()
            # Check if any pose keyword is in this tag
            is_pose_tag = any(keyword in tag_lower for keyword in pose_keywords)
            if not is_pose_tag:
                filtered.append(tag)
        return filtered

    def add_feature(self, features: List[str], value: Any, suffix: str = "") -> None:
        """Add a feature to the list if value is valid"""
        if not self.should_skip(value):
            if suffix:
                features.append(f"{value} {suffix}")
            else:
                features.append(str(value))

    def parse_body_features(self, anatomical: Dict, core_traits: Dict) -> List[str]:
        """Parse body features into descriptive list, using rich descriptions where available"""
        features = []
        
        # Use core_aesthetic_traits.body_type if available (rich description)
        body_type = core_traits.get("body_type", "")
        if body_type and not self.should_skip(body_type):
            features.append(body_type)
        else:
            # Fallback to anatomical build
            if "build" in anatomical and not self.should_skip(anatomical["build"]):
                features.append(f"{anatomical['build']} build")
        
        # Height (skip if using rich body_type that likely includes it)
        if not body_type and "height" in anatomical and not self.should_skip(anatomical["height"]):
            features.append(f"{anatomical['height']} height")
        
        # Skin - prefer description field, fallback to components
        if "skin" in anatomical:
            skin = anatomical["skin"]
            if isinstance(skin, dict):
                skin_desc = skin.get("description", "")
                if skin_desc and not self.should_skip(skin_desc):
                    features.append(skin_desc)
                else:
                    # Fallback to component fields
                    if "overall_tone" in skin and not self.should_skip(skin["overall_tone"]):
                        features.append(f"{skin['overall_tone']} skin")
                    if "texture" in skin and not self.should_skip(skin["texture"]):
                        features.append(f"{skin['texture']} skin")
                    if "sheen" in skin and not self.should_skip(skin["sheen"]):
                        features.append(f"{skin['sheen']} sheen")
                
                # Freckles
                freckles = skin.get("freckles", {})
                if isinstance(freckles, dict):
                    density = freckles.get("density", "")
                    if density and not self.should_skip(density) and density != "none":
                        features.append(f"{density} freckles")
                
                # Marks - filter out "none"
                marks = skin.get("marks", [])
                if isinstance(marks, list):
                    for mark in marks:
                        if not self.should_skip(mark):
                            features.append(mark)
        
        # Breasts - prefer description, fallback to components
        if "breasts" in anatomical:
            breasts = anatomical["breasts"]
            if isinstance(breasts, dict):
                breast_desc = breasts.get("description", "")
                if breast_desc and not self.should_skip(breast_desc):
                    features.append(f"{breast_desc} breasts")
                else:
                    parts = []
                    if "size" in breasts and not self.should_skip(breasts["size"]):
                        parts.append(breasts["size"])
                    if "shape" in breasts and not self.should_skip(breasts["shape"]):
                        parts.append(breasts["shape"])
                    if parts:
                        features.append(f"{' '.join(parts)} breasts")
                    
                    if "firmness" in breasts and not self.should_skip(breasts["firmness"]):
                        features.append(f"{breasts['firmness']} breasts")
                
                # Areola
                areola = breasts.get("areola", {})
                if isinstance(areola, dict):
                    areola_parts = []
                    if "color" in areola and not self.should_skip(areola["color"]):
                        areola_parts.append(areola["color"])
                    if "diameter" in areola and not self.should_skip(areola["diameter"]):
                        areola_parts.append(areola["diameter"])
                    if areola_parts:
                        features.append(f"{' '.join(areola_parts)} areola")
        
        # Body regions - simplified
        if "belly" in anatomical and not self.should_skip(anatomical["belly"]):
            features.append(f"{anatomical['belly']} belly")
        
        if "waist" in anatomical and not self.should_skip(anatomical["waist"]):
            features.append(f"{anatomical['waist']} waist")
        
        # Hips
        if "hips" in anatomical:
            hips = anatomical["hips"]
            if isinstance(hips, dict):
                if "size" in hips and not self.should_skip(hips["size"]):
                    features.append(f"{hips['size']} hips")
            elif not self.should_skip(hips):
                features.append(f"{hips} hips")
        
        # Butt - prefer combined description
        if "butt" in anatomical:
            butt = anatomical["butt"]
            if isinstance(butt, dict):
                butt_parts = []
                if "size" in butt and not self.should_skip(butt["size"]):
                    butt_parts.append(butt["size"])
                if "shape" in butt and not self.should_skip(butt["shape"]):
                    butt_parts.append(butt["shape"])
                if butt_parts:
                    features.append(f"{' '.join(butt_parts)} butt")
            elif not self.should_skip(butt):
                features.append(f"{butt} butt")
        
        # Legs
        if "legs" in anatomical:
            legs = anatomical["legs"]
            if isinstance(legs, dict):
                if "thighs" in legs and not self.should_skip(legs["thighs"]):
                    features.append(f"{legs['thighs']} thighs")
            elif not self.should_skip(legs):
                features.append(f"{legs} legs")
        
        # Shoulders
        if "shoulders" in anatomical and not self.should_skip(anatomical["shoulders"]):
            features.append(f"{anatomical['shoulders']} shoulders")
        
        # Neck
        if "neck" in anatomical and not self.should_skip(anatomical["neck"]):
            features.append(f"{anatomical['neck']} neck")
        
        # Nails
        if "nails" in anatomical:
            nails = anatomical["nails"]
            if isinstance(nails, dict):
                nail_parts = []
                for key in ["length", "shape", "color"]:
                    if key in nails and not self.should_skip(nails[key]):
                        nail_parts.append(nails[key])
                if nail_parts:
                    features.append(f"{' '.join(nail_parts)} nails")
        
        return features

    def parse_face_to_csv(self, anatomical: Dict) -> str:
        """Parse face features into CSV format: feature,value"""
        face_data = anatomical.get("face", {})
        if not face_data:
            return ""
        
        csv_lines = []
        
        # Standard face features
        face_fields = ["nose", "lips", "eye_shape", "eye_color", "cheekbones", "jaw", "chin"]
        for field in face_fields:
            if field in face_data:
                csv_lines.append(f"{field},{face_data[field]}")
        
        # Eyes (complex structure)
        if "eyes" in face_data:
            eyes = face_data["eyes"]
            if isinstance(eyes, dict):
                if "shape" in eyes:
                    csv_lines.append(f"eye_shape,{eyes['shape']}")
                if "color" in eyes:
                    csv_lines.append(f"eye_color,{eyes['color']}")
                if "size" in eyes:
                    csv_lines.append(f"eye_size,{eyes['size']}")
        
        # Additional facial features
        if "eyebrows" in anatomical:
            csv_lines.append(f"eyebrows,{anatomical['eyebrows']}")
        
        if "eyelashes" in anatomical:
            csv_lines.append(f"eyelashes,{anatomical['eyelashes']}")
        
        return "\n".join(csv_lines)

    def csv_to_prompt(self, csv_string: str) -> str:
        """Convert CSV format to natural language prompt: 'button nose, full lips'"""
        if not csv_string:
            return ""
        
        prompt_parts = []
        for line in csv_string.strip().split('\n'):
            if ',' in line:
                feature, value = line.split(',', 1)
                
                # Eye features - convert to "value eyes"
                if feature.startswith("eye"):
                    prompt_parts.append(f"{value} eyes")
                
                # Genital features - clean up field names
                elif feature.startswith("labia_majora"):
                    if "size" in feature:
                        prompt_parts.append(f"{value} labia majora")
                    elif "color" in feature:
                        prompt_parts.append(f"{value} labia majora")
                elif feature.startswith("labia_minora"):
                    if "size" in feature:
                        prompt_parts.append(f"{value} labia minora")
                    elif "color" in feature:
                        prompt_parts.append(f"{value} labia minora")
                elif feature.startswith("clitoris"):
                    if "visibility" in feature:
                        prompt_parts.append(f"{value} clitoris")
                    elif "hood" in feature:
                        prompt_parts.append(f"{value} clitoral hood")
                elif feature == "vaginal_opening":
                    prompt_parts.append(f"{value} vaginal opening")
                elif feature == "pubic_mound":
                    prompt_parts.append(f"{value} pubic mound")
                elif feature.startswith("pubic_hair"):
                    if "style" in feature:
                        prompt_parts.append(f"{value} pubic hair")
                    elif "density" in feature:
                        prompt_parts.append(f"{value} pubic hair")
                    elif "color" in feature:
                        prompt_parts.append(f"{value} pubic hair")
                
                # Penis features
                elif feature.startswith("penis"):
                    part = feature.replace("penis_", "")
                    if part == "length" or part == "girth":
                        prompt_parts.append(f"{value} penis")
                    elif part == "shape":
                        prompt_parts.append(f"{value} penis")
                    elif part == "veins":
                        prompt_parts.append(f"{value} veins")
                    elif part == "color":
                        prompt_parts.append(f"{value} penis")
                    elif part == "head_size":
                        prompt_parts.append(f"{value} penis head")
                elif feature == "circumcision":
                    prompt_parts.append(value)
                elif feature.startswith("testicles"):
                    part = feature.replace("testicles_", "")
                    if part == "size":
                        prompt_parts.append(f"{value} testicles")
                    elif part == "hang":
                        prompt_parts.append(f"{value} testicles")
                    elif part == "hair":
                        prompt_parts.append(f"{value} scrotal hair")
                
                # Standard features: "value feature"
                else:
                    prompt_parts.append(f"{value} {feature}")
        
        return ", ".join(prompt_parts)

    def parse_genitals_to_csv(self, anatomical: Dict) -> str:
        """Parse genital features into CSV format: feature,value"""
        genitals = anatomical.get("genitals", {})
        if not genitals:
            return ""
        
        csv_lines = []
        
        # Check if female or male
        if "female" in genitals:
            female = genitals["female"]
            if isinstance(female, dict):
                # Labia majora
                if "labia_majora" in female:
                    lm = female["labia_majora"]
                    if isinstance(lm, dict):
                        if "size" in lm:
                            csv_lines.append(f"labia_majora_size,{lm['size']}")
                        if "color" in lm:
                            csv_lines.append(f"labia_majora_color,{lm['color']}")
                
                # Labia minora
                if "labia_minora" in female:
                    lmi = female["labia_minora"]
                    if isinstance(lmi, dict):
                        if "size" in lmi:
                            csv_lines.append(f"labia_minora_size,{lmi['size']}")
                        if "color" in lmi:
                            csv_lines.append(f"labia_minora_color,{lmi['color']}")
                
                # Clitoris
                if "clitoris" in female:
                    clit = female["clitoris"]
                    if isinstance(clit, dict):
                        if "visibility" in clit:
                            csv_lines.append(f"clitoris_visibility,{clit['visibility']}")
                        if "hood" in clit:
                            csv_lines.append(f"clitoris_hood,{clit['hood']}")
                
                # Other features
                if "vaginal_opening" in female:
                    csv_lines.append(f"vaginal_opening,{female['vaginal_opening']}")
                if "pubic_mound" in female:
                    csv_lines.append(f"pubic_mound,{female['pubic_mound']}")
                
                # Pubic hair
                if "pubic_hair" in female:
                    ph = female["pubic_hair"]
                    if isinstance(ph, dict):
                        if "style" in ph:
                            csv_lines.append(f"pubic_hair_style,{ph['style']}")
                        if "density" in ph:
                            csv_lines.append(f"pubic_hair_density,{ph['density']}")
                        if "color" in ph:
                            csv_lines.append(f"pubic_hair_color,{ph['color']}")
        
        elif "male" in genitals:
            male = genitals["male"]
            if isinstance(male, dict):
                # Penis
                if "penis" in male:
                    penis = male["penis"]
                    if isinstance(penis, dict):
                        penis_fields = ["length", "girth", "shape", "circumcision", "veins", "color", "head_size"]
                        for field in penis_fields:
                            if field in penis:
                                csv_lines.append(f"penis_{field},{penis[field]}")
                
                # Testicles
                if "testicles" in male:
                    testes = male["testicles"]
                    if isinstance(testes, dict):
                        if "size" in testes:
                            csv_lines.append(f"testicles_size,{testes['size']}")
                        if "hang" in testes:
                            csv_lines.append(f"testicles_hang,{testes['hang']}")
                        if "hair" in testes:
                            csv_lines.append(f"testicles_hair,{testes['hair']}")
                
                # Pubic hair
                if "pubic_hair" in male:
                    ph = male["pubic_hair"]
                    if isinstance(ph, dict):
                        if "style" in ph:
                            csv_lines.append(f"pubic_hair_style,{ph['style']}")
                        if "density" in ph:
                            csv_lines.append(f"pubic_hair_density,{ph['density']}")
                        if "color" in ph:
                            csv_lines.append(f"pubic_hair_color,{ph['color']}")
        
        return "\n".join(csv_lines)

    def parse_hair(self, anatomical: Dict, core_traits: Dict = None) -> str:
        """Parse hair into descriptive text, preferring rich description from core_traits"""
        # Prefer core_traits.hair_style if available (rich description)
        if core_traits:
            hair_style = core_traits.get("hair_style", "")
            if hair_style and not self.should_skip(hair_style):
                return hair_style
        
        # Fallback to anatomical hair components
        hair = anatomical.get("hair", {})
        if not hair:
            return ""
        
        hair_parts = []
        
        if "length" in hair and not self.should_skip(hair["length"]):
            hair_parts.append(hair["length"])
        if "type" in hair and not self.should_skip(hair["type"]):
            hair_parts.append(hair["type"])
        if "color" in hair and not self.should_skip(hair["color"]):
            hair_parts.append(hair["color"])
        if "style" in hair and not self.should_skip(hair["style"]):
            hair_parts.append(f"styled in {hair['style']}")
        
        return " ".join(hair_parts) + " hair" if hair_parts else ""

    def parse_clothing(self, persona: Dict) -> str:
        """Parse clothing/fashion from stylistic_atmosphere"""
        aesthetic = persona.get("aesthetic_persona", {})
        stylistic = aesthetic.get("stylistic_atmosphere", {})
        
        clothing_parts = []
        
        # Fashion style
        if "fashion_style" in stylistic:
            clothing_parts.append(stylistic["fashion_style"])
        
        # Texture language (describes materials)
        if "texture_language" in stylistic:
            textures = stylistic["texture_language"]
            if isinstance(textures, list):
                clothing_parts.extend(textures)
        
        return ", ".join(clothing_parts) if clothing_parts else ""

    def parse_environment(self, persona: Dict, camera_override: str = "from_json", pose_override: str = "none") -> str:
        """
        Parse environmental context, camera angle, and optionally pose.
        
        Args:
            persona: The persona data
            camera_override: Camera angle to use (or "from_json" to use JSON value)
            pose_override: Pose to include (or "from_json" to use JSON value, "none" to exclude)
        
        Returns:
            Environment description string
        """
        aesthetic = persona.get("aesthetic_persona", {})
        visual = aesthetic.get("visual_context", {})
        
        env_parts = []
        
        # Environmental context
        if "environmental_context" in visual:
            env_parts.append(visual["environmental_context"])
        
        # Camera angle - use override or parse from JSON
        if camera_override == "from_json":
            # Try to extract from photographic_angle
            if "photographic_angle" in visual:
                env_parts.append(visual["photographic_angle"])
        elif camera_override != "none":
            # Use the override
            env_parts.append(camera_override)
        
        # Pose - optionally include from JSON or override
        if pose_override == "from_json":
            # Try to extract from pose_language
            if "pose_language" in visual:
                env_parts.append(visual["pose_language"])
        elif pose_override != "none":
            # Use the override
            env_parts.append(pose_override)
        
        return ", ".join(env_parts) if env_parts else ""

    def generate_negative_prompt(self, anatomical: Dict, preset: str = "light") -> str:
        """
        Generate negative prompt based on preset level.
        
        Presets:
        - minimal: Only critical safety tags (child content, deformations)
        - light: Minimal + basic quality issues (blur, low quality)  
        - medium: Light + technical issues (watermarks, artifacts) + some opposites
        - strong: Everything (original aggressive version)
        """
        negative_tags = []
        
        # MINIMAL - Critical safety (always included in all presets)
        safety_tags = [
            "child", "childish", "infant", "baby", "toddler",
            "extra limbs", "missing limbs", "extra fingers", "missing fingers",
            "extra arms", "extra legs", "mutated hands"
        ]
        negative_tags.extend(safety_tags)
        
        if preset == "minimal":
            return ", ".join(negative_tags)
        
        # LIGHT - Add basic quality negatives
        quality_tags = [
            "low quality", "worst quality", "blurry", "out of focus",
            "bad anatomy", "bad proportions", "poorly drawn face", "poorly drawn hands"
        ]
        negative_tags.extend(quality_tags)
        
        if preset == "light":
            return ", ".join(negative_tags)
        
        # MEDIUM - Add technical issues and some opposites
        technical_tags = [
            "low resolution", "jpeg artifacts", "watermark", "signature", 
            "text", "logo", "username"
        ]
        negative_tags.extend(technical_tags)
        
        # Add some body type opposites (less aggressive than strong)
        if "build" in anatomical:
            build = anatomical["build"].lower()
            build_negatives = {
                "slim": ["overweight", "obese"],
                "athletic": ["out of shape", "flabby"],
                "petite": ["large"],
                "curvy": ["flat", "boyish"],
                "muscular": ["weak", "frail"],
                "heavyset": ["skinny", "thin"],
                "plus-size": ["skinny", "thin"]
            }
            if build in build_negatives:
                negative_tags.extend(build_negatives[build])
        
        if preset == "medium":
            return ", ".join(negative_tags)
        
        # STRONG - Add everything (original aggressive version)
        strong_quality = [
            "ugly", "deformed", "disfigured", "mutation", "deformed face"
        ]
        negative_tags.extend(strong_quality)
        
        # More aggressive body opposites
        if "build" in anatomical:
            build = anatomical["build"].lower()
            build_negatives_strong = {
                "slim": ["fat", "chubby", "plus-size"],
                "athletic": ["skinny", "frail"],
                "petite": ["tall", "big"],
                "curvy": ["slim", "thin"],
                "muscular": ["skinny"],
                "heavyset": ["slim"],
                "plus-size": ["slim"]
            }
            if build in build_negatives_strong:
                negative_tags.extend(build_negatives_strong[build])
        
        # Breast size opposites (strong only)
        if "breasts" in anatomical:
            breasts = anatomical["breasts"]
            if isinstance(breasts, dict) and "size" in breasts:
                size = breasts["size"].lower()
                breast_negatives = {
                    "flat": ["large breasts", "huge breasts"],
                    "small": ["huge breasts", "gigantic breasts"],
                    "medium": ["flat chest", "gigantic breasts"],
                    "large": ["flat chest", "small breasts"],
                    "very large": ["flat chest", "small breasts"]
                }
                if size in breast_negatives:
                    negative_tags.extend(breast_negatives[size])
        
        # Hair negatives (strong only)
        if "hair" in anatomical:
            hair = anatomical["hair"]
            if isinstance(hair, dict) and "length" in hair:
                length = hair["length"].lower()
                if length == "long" or length == "very long":
                    negative_tags.append("bald")
                elif length == "short":
                    negative_tags.append("very long hair")
                elif length == "bald":
                    negative_tags.append("hair")
        
        # Skin quality negatives (strong only)
        negative_tags.extend([
            "wrinkled", "aged skin", "damaged skin", "acne",
            "skin blemishes", "scarred"
        ])
        
        # Technical quality (strong only)
        negative_tags.extend([
            "grainy", "noisy", "distorted", "oversaturated"
        ])
        
        return ", ".join(negative_tags)


    def parse_persona(self, persona_json: str, include_clothing: bool, 
                     include_environment: bool,
                     prepend_to_prompt: str = "", append_to_prompt: str = "",
                     camera_angle: str = "from_json", include_pose: str = "none",
                     negative_prompt_preset: str = "light", custom_negative: str = "") -> Tuple:
        """
        Main parsing function - extracts all relevant data from Aesthetic Persona JSON
        
        Args:
            persona_json: The aesthetic persona JSON string
            include_clothing: Whether to parse clothing info
            include_environment: Whether to parse environment info
            age_override: Force a specific age (0 = use from JSON)
            prepend_to_prompt: Text to add before the positive prompt
            append_to_prompt: Text to add after the positive prompt
            camera_angle: Camera perspective (from_json/eye level/low angle/etc/none)
            include_pose: Pose to include (none/from_json/standing/sitting/etc)
            negative_prompt_preset: Preset level (minimal/light/medium/strong/custom)
            custom_negative: Custom negative prompt (only used if preset = custom)
        
        Returns:
            Tuple of (positive_prompt, negative_prompt, face_description, face_csv, 
                     genital_description, genital_csv, clothing_description, 
                     environment_description, metadata_json, debug_info)
        """
        try:
            persona_data = json.loads(persona_json)
        except json.JSONDecodeError as e:
            error_msg = f"Error: Invalid JSON - {str(e)}"
            return (error_msg, "", "", "", "", "", "", "", "{}", "")
        
        # Extract anatomical data
        aesthetic = persona_data.get("aesthetic_persona", {})
        anatomical = aesthetic.get("anatomical_description", {})
        core_traits = aesthetic.get("core_aesthetic_traits", {})
        
        # Extract age (value and category)
        age_value, age_category = self.extract_age(persona_data)
        
        # Parse body features (pass core_traits for rich descriptions)
        body_features = self.parse_body_features(anatomical, core_traits)
        body_description = f"{age_category}, " + ", ".join(body_features) if body_features else age_category
        
        # Parse hair (pass core_traits for rich description)
        hair_description = self.parse_hair(anatomical, core_traits)
        
        # Parse clothing (optional)
        clothing_description = ""
        if include_clothing:
            clothing_description = self.parse_clothing(persona_data)
        
        # Parse environment with camera angle and pose (optional)
        environment_description = ""
        if include_environment:
            environment_description = self.parse_environment(persona_data, camera_angle, include_pose)
        
        # Parse face early so we can include in positive prompt
        face_csv = self.parse_face_to_csv(anatomical)
        face_description = self.csv_to_prompt(face_csv)
        
        # Use core_traits.facial_features if available (rich description)
        facial_features = core_traits.get("facial_features", "")
        if facial_features and not self.should_skip(facial_features):
            face_for_prompt = facial_features
        else:
            face_for_prompt = face_description
        
        # Build base positive prompt (body + face + hair + optional clothing + optional environment)
        positive_parts = [body_description]
        if face_for_prompt:
            positive_parts.append(face_for_prompt)
        if hair_description:
            positive_parts.append(hair_description)
        if include_clothing and clothing_description:
            positive_parts.append(clothing_description)
        if include_environment and environment_description:
            positive_parts.append(environment_description)
        base_positive_prompt = ", ".join(positive_parts)
        
        # Apply prepend and append
        final_parts = []
        if prepend_to_prompt and prepend_to_prompt.strip():
            final_parts.append(prepend_to_prompt.strip())
        final_parts.append(base_positive_prompt)
        if append_to_prompt and append_to_prompt.strip():
            final_parts.append(append_to_prompt.strip())
        
        # Append technical_layer prompt_tags (filter pose tags if pose is overridden)
        technical_layer = aesthetic.get("technical_layer", {})
        prompt_tags = technical_layer.get("prompt_tags", [])
        if prompt_tags:
            # Filter out pose-related tags if not using pose from JSON
            if include_pose != "from_json":
                prompt_tags = self.filter_pose_tags(prompt_tags)
            if prompt_tags:
                final_parts.append(", ".join(prompt_tags))
        
        positive_prompt = ", ".join(final_parts)
        
        # Generate negative prompt based on preset or use custom
        if negative_prompt_preset == "custom":
            negative_prompt = custom_negative.strip() if custom_negative else ""
        else:
            negative_prompt = self.generate_negative_prompt(anatomical, negative_prompt_preset)
        
        # Append technical_layer negative_tags (cleaned)
        negative_tags_from_json = technical_layer.get("negative_tags", [])
        if negative_tags_from_json:
            cleaned_tags = self.clean_negative_tags(negative_tags_from_json)
            if cleaned_tags:
                if negative_prompt:
                    negative_prompt += ", " + ", ".join(cleaned_tags)
                else:
                    negative_prompt = ", ".join(cleaned_tags)
        
        # Parse genitals - both CSV and prompt-ready
        genital_csv = self.parse_genitals_to_csv(anatomical)
        genital_description = self.csv_to_prompt(genital_csv)
        
        # Build metadata
        metadata = {
            "age_value": age_value,
            "age_category": age_category,
            "name": aesthetic.get("identity", {}).get("name", ""),
            "body_features_count": len(body_features),
            "has_face_data": bool(face_csv),
            "has_genital_data": bool(genital_csv),
            "has_hair_data": bool(hair_description),
            "includes_clothing": include_clothing and bool(clothing_description),
            "includes_environment": include_environment and bool(environment_description),
            "camera_angle": camera_angle,
            "include_pose": include_pose,
            "positive_prompt_length": len(positive_prompt),
            "negative_prompt_length": len(negative_prompt),
            "negative_prompt_preset": negative_prompt_preset,
            "has_prepend": bool(prepend_to_prompt and prepend_to_prompt.strip()),
            "has_append": bool(append_to_prompt and append_to_prompt.strip())
        }
        
        # Build debug info (full breakdown)
        debug_parts = [
            f"=== PREPEND ===\n{prepend_to_prompt.strip()}" if prepend_to_prompt and prepend_to_prompt.strip() else "",
            f"\n=== BODY ===\n{body_description}",
            f"\n=== HAIR ===\n{hair_description}" if hair_description else "",
            f"\n=== APPEND ===\n{append_to_prompt.strip()}" if append_to_prompt and append_to_prompt.strip() else "",
            f"\n=== FACE ===\n{face_description}" if face_description else "",
            f"\n=== FACE CSV ===\n{face_csv}" if face_csv else "",
            f"\n=== GENITALS ===\n{genital_description}" if genital_description else "",
            f"\n=== GENITAL CSV ===\n{genital_csv}" if genital_csv else "",
            f"\n=== CLOTHING ===\n{clothing_description}" if clothing_description else "",
            f"\n=== ENVIRONMENT ===\n{environment_description}" if environment_description else ""
        ]
        debug_info = "\n".join([p for p in debug_parts if p])
        
        return (
            positive_prompt,
            negative_prompt,
            face_description,
            face_csv,
            genital_description,
            genital_csv,
            clothing_description,
            environment_description,
            json.dumps(metadata, indent=2),
            debug_info,
            age_value,
            age_category
        )


# Node registration
NODE_CLASS_MAPPINGS = {
    "AestheticPersonaParser": AestheticPersonaParser
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "AestheticPersonaParser": "Import Aesthetic Persona"
}


# Testing
if __name__ == "__main__":
    test_persona = {
        "aesthetic_persona": {
            "identity": {
                "name": "Test Persona",
                "description": "Athletic woman"
            },
            "core_aesthetic_traits": {
                "age": {
                    "value": 28,
                    "category": "adult"
                },
                "body_type": "athletic",
                "facial_features": "high cheekbones",
                "hair_style": "long wavy"
            },
            "anatomical_description": {
                "build": "athletic",
                "height": "average",
                "hair": {
                    "length": "long",
                    "type": "wavy",
                    "color": "brown"
                },
                "face": {
                    "nose": "button",
                    "lips": "full",
                    "eyes": {
                        "shape": "almond",
                        "color": "green"
                    },
                    "cheekbones": "high"
                },
                "skin": {
                    "overall_tone": "olive",
                    "texture": "smooth",
                    "marks": ["freckles"]
                },
                "breasts": {
                    "size": "medium",
                    "shape": "teardrop",
                    "nipples": {
                        "size": "medium",
                        "color": "pink"
                    }
                },
                "genitals": {
                    "female": {
                        "labia_majora": {
                            "size": "medium",
                            "color": "pink"
                        },
                        "labia_minora": {
                            "size": "small",
                            "color": "pink"
                        },
                        "pubic_hair": {
                            "style": "trimmed",
                            "density": "medium",
                            "color": "brown"
                        }
                    }
                }
            },
            "stylistic_atmosphere": {
                "fashion_style": "casual chic",
                "texture_language": ["cotton", "denim"]
            },
            "visual_context": {
                "environmental_context": "urban cafe",
                "photographic_angle": "mid-shot"
            },
            "technical_layer": {
                "prompt_tags": ["8k", "detailed skin", "sharp focus"],
                "negative_tags": ["cartoon", "anime", "3d render"]
            }
        }
    }
    
    parser = AestheticPersonaParser()
    results = parser.parse_persona(
        json.dumps(test_persona),
        include_clothing=True,
        include_environment=True,
        prepend_to_prompt="masterpiece, best quality, photorealistic",
        append_to_prompt="professional photography, studio lighting"
    )
    
    print("=== POSITIVE PROMPT (with prepend/append) ===")
    print(results[0])
    print("\n=== NEGATIVE PROMPT ===")
    print(results[1])
    print("\n=== FACE DESCRIPTION (Prompt-Ready) ===")
    print(results[2])
    print("\n=== FACE CSV (For Processing) ===")
    print(results[3])
    print("\n=== GENITAL DESCRIPTION (Prompt-Ready) ===")
    print(results[4])
    print("\n=== GENITAL CSV (For Processing) ===")
    print(results[5])
    print("\n=== CLOTHING ===")
    print(results[6])
    print("\n=== ENVIRONMENT ===")
    print(results[7])
    print("\n=== METADATA ===")
    print(results[8])
    print("\n=== DEBUG INFO ===")
    print(results[9])
    print("\n=== AGE VALUE ===")
    print(results[10])
    print("\n=== AGE CATEGORY ===")
    print(results[11])