# HappyWan cloud video nodes for ComfyUI

Generate a video from text, keyframes or multimodal references in ComfyUI. Editing and extension run on BeatAPI and return a media URL and task ID. The four nodes use the Python standard library and require no local video weights or GPU memory for inference.

## Related Projects

[MCP server](https://github.com/erickkkyt/happywan-mcp) · [Python & Node SDK](https://github.com/erickkkyt/happywan-api-sdk) · [n8n node](https://github.com/erickkkyt/n8n-nodes-happywan) · [Prompt repository](https://github.com/BeatAPI/awesome-happywan-prompts) · [HappyWan API](https://beatapi.io/happywan-api) · [Video gallery](https://beatapi.io/happywan-prompts) · [Hosted MCP](https://beatapi.io/mcp)

## Install and run

```sh
cd /path/to/ComfyUI/custom_nodes
git clone https://github.com/erickkkyt/comfyui-happywan
```

Set `BEATAPI_API_KEY` in the environment that launches ComfyUI, then restart it. Create the key in the [dashboard](https://beatapi.io/dashboard/apikeys). Each node also accepts an optional key input. Prefer the environment when saving or sharing workflows because widget values can be serialized.

Open [the 45-second workflow](workflows/happywan_45s_comfyui_workflow.json) using **Workflow → Open** or drag the JSON file onto the canvas. Change the prompt and queue once. The sample runs at 480p and costs $1.5885 for 45 output seconds at the [December 8 schedule](https://beatapi.io/blog/happywan-api-pricing). For a smaller first run, select four seconds ($0.1412).

| Node in video/BeatAPI | Input | Output |
| --- | --- | --- |
| Text to Video | Prompt, duration, ratio | Video URL and task ID |
| First and Last Frame | One or two public HTTPS image URLs, one per line | Video guided by the start and optional end frame |
| Reference to Video | Separate lists of image, video and audio URLs | Video guided by numbered references |
| Edit or Extend | Public MP4/MOV, edit instructions or continuation prompt | Edited video or new continuation segment |

All nodes expose 480p, 720p and 1080p, audio generation and a seed. Use −1 for a random seed; 0 is valid. Duration is 4–45 seconds for generation and extension. Edit keeps the source duration and ignores that widget. Edit and extend use the native aspect ratio. The nodes wait up to 30 minutes; attach the URL output to a downstream string consumer or read the execution history. Download the resulting file while the URL is available.

## Test without a key

```sh
python3 -m unittest
```

Tests check node registration, the workflow’s widget order, all four input modes and output extraction.
