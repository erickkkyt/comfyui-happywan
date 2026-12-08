"""Cloud nodes return the media URL and task ID; no local model download."""
from .client import HappyWanClient, RESOLUTIONS, RATIOS


def _urls(text):
    return [line.strip() for line in text.splitlines() if line.strip()]


class _VideoNode:
    CATEGORY = "video/BeatAPI"
    FUNCTION = "generate"
    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("video_url", "task_id")
    OUTPUT_NODE = True
    mode = "text"

    @classmethod
    def INPUT_TYPES(cls):
        fields = {
            "prompt": ("STRING", {"multiline": True, "default": ""}),
            "resolution": (list(RESOLUTIONS), {"default": "720p"}),
            "duration": ("INT", {"default": 5, "min": 4, "max": 45}),
            "aspect_ratio": (["auto", *RATIOS], {"default": "auto"}),
            "generate_audio": ("BOOLEAN", {"default": True}),
            "seed": ("INT", {"default": -1, "min": -1, "max": 2147483647}),
        }
        if cls.mode == "frames":
            fields["frames"] = ("STRING", {"multiline": True, "default": "", "tooltip": "First and optional last frame HTTPS URLs, one per line"})
        if cls.mode == "reference":
            for kind in ("reference_images", "reference_videos", "reference_audios"):
                fields[kind] = ("STRING", {"multiline": True, "default": "", "tooltip": "One public HTTPS URL per line"})
        if cls.mode == "edit_extend":
            fields["operation"] = (["edit", "extend"],)
            fields["source_video"] = ("STRING", {"default": ""})
            fields["aspect_ratio"] = (["adaptive"],)
        return {"required": fields, "optional": {
            "api_key": ("STRING", {"default": "", "tooltip": "Prefer the BEATAPI_API_KEY environment variable. Widget values can be saved with a workflow."})
        }}

    def generate(self, prompt, resolution, duration, aspect_ratio, generate_audio, seed, api_key="", **media):
        options = {"resolution": resolution, "generate_audio": generate_audio, "duration": duration}
        if seed != -1:
            options["seed"] = seed
        if aspect_ratio != "auto":
            options["aspect_ratio"] = aspect_ratio
        if self.mode == "frames":
            options["images"] = _urls(media["frames"])
        if self.mode == "reference":
            options["task_type"] = "reference"
            for field in ("reference_images", "reference_videos", "reference_audios"):
                urls = _urls(media[field])
                if urls:
                    options[field] = urls
        if self.mode == "edit_extend":
            options.update(task_type=media["operation"], reference_videos=[media["source_video"].strip()])
            if media["operation"] == "edit":
                options.pop("duration")
        client = HappyWanClient(api_key)
        task = client.submit(prompt, **options)
        result = client.wait_for_task(task["id"])
        url = result["output"]["media"][0]["url"]
        return {"ui": {"text": [url]}, "result": (url, task["id"])}


class HappyWanTextToVideo(_VideoNode):
    """Generate a video from a text prompt."""


class HappyWanImageToVideo(_VideoNode):
    mode = "frames"


class HappyWanReferenceToVideo(_VideoNode):
    mode = "reference"


class HappyWanVideoEditExtend(_VideoNode):
    mode = "edit_extend"


NODE_CLASS_MAPPINGS = {cls.__name__: cls for cls in (
    HappyWanTextToVideo, HappyWanImageToVideo, HappyWanReferenceToVideo, HappyWanVideoEditExtend
)}
NODE_DISPLAY_NAME_MAPPINGS = {
    "HappyWanTextToVideo": "HappyWan · Text to Video",
    "HappyWanImageToVideo": "HappyWan · First and Last Frame",
    "HappyWanReferenceToVideo": "HappyWan · Reference to Video",
    "HappyWanVideoEditExtend": "HappyWan · Edit or Extend",
}
