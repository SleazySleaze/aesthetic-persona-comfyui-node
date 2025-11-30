from .comfyui_aesthetic_persona_parser import AestheticPersonaParser

NODE_CLASS_MAPPINGS = {
    "AestheticPersonaParser": AestheticPersonaParser
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "AestheticPersonaParser": "Import Aesthetic Persona"
}

__all__ = ['NODE_CLASS_MAPPINGS', 'NODE_DISPLAY_NAME_MAPPINGS']