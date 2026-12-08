import importlib.util
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("happywan_nodes", ROOT / "__init__.py",
                                              submodule_search_locations=[str(ROOT)])
package = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = package
spec.loader.exec_module(package)
from happywan_nodes.client import build_payload
from happywan_nodes.nodes import NODE_CLASS_MAPPINGS

URL = "https://example.org/input.mp4"


class NodeTest(unittest.TestCase):
    def test_schema_and_workflow(self):
        self.assertEqual(len(NODE_CLASS_MAPPINGS), 4)
        for cls in NODE_CLASS_MAPPINGS.values():
            self.assertEqual(cls.RETURN_NAMES, ("video_url", "task_id"))
            self.assertIn("api_key", cls.INPUT_TYPES()["optional"])
            self.assertEqual(cls.INPUT_TYPES()["required"]["duration"][1]["max"], 45)
        doc = json.loads((ROOT / "workflows/happywan_45s_comfyui_workflow.json").read_text())
        node = doc["nodes"][0]
        names = list(NODE_CLASS_MAPPINGS[node["type"]].INPUT_TYPES()["required"]) + ["api_key"]
        self.assertEqual(len(names), len(node["widgets_values"]))
        fields = dict(zip(names, node["widgets_values"]))
        self.assertEqual(fields["duration"], 45)
        self.assertEqual(fields["api_key"], "")

    def test_all_modes(self):
        for name, media, mode in (
            ("HappyWanTextToVideo", {}, None),
            ("HappyWanImageToVideo", {"frames": URL + "\n" + URL}, None),
            ("HappyWanReferenceToVideo", {"reference_images": URL, "reference_videos": "", "reference_audios": URL}, "reference"),
            ("HappyWanVideoEditExtend", {"source_video": URL, "operation": "edit"}, "edit"),
            ("HappyWanVideoEditExtend", {"source_video": URL, "operation": "extend"}, "extend"),
        ):
            with self.subTest(name=name, mode=mode), patch("happywan_nodes.nodes.HappyWanClient") as make:
                client = make.return_value
                client.submit.return_value = {"id": "job"}
                client.wait_for_task.return_value = {"output": {"media": [{"url": URL}]}}
                result = NODE_CLASS_MAPPINGS[name]().generate("test", "480p", 4,
                    "adaptive" if mode in ("edit", "extend") else "auto", False, 0, **media)
                args, options = client.submit.call_args
                self.assertEqual(build_payload(*args, **options).get("task_type"), mode)
                self.assertEqual("duration" in options, mode != "edit")
                self.assertEqual(result["result"], (URL, "job"))

    @patch("happywan_nodes.nodes.HappyWanClient")
    def test_edit_and_extend_trim_pasted_video_url(self, make_client):
        client = make_client.return_value
        client.submit.return_value = {"id": "job"}
        client.wait_for_task.return_value = {"output": {"media": [{"url": URL}]}}
        node = NODE_CLASS_MAPPINGS["HappyWanVideoEditExtend"]()
        for operation in ("edit", "extend"):
            with self.subTest(operation=operation):
                node.generate("follow the dancer", "480p", 4, "adaptive", True, -1,
                              source_video="  " + URL + "\r\n", operation=operation)
                self.assertEqual(client.submit.call_args.kwargs["reference_videos"], [URL])

    def test_audio_needs_visual_reference(self):
        with self.assertRaises(ValueError):
            build_payload("test", reference_audios=[URL])
