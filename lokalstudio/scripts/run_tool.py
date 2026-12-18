"""Run a Lokalstudio workflow by its English tool name."""
import argparse
import runpy
import sys

TOOLS = {
    "audio-workshop": "audio_workshop",
    "cgi-review": "cgi_review",
    "engine-measure": "engine_measure",
    "film-check": "film_check",
    "film-delivery": "film_delivery",
    "film-transfer": "film_transfer",
    "film-workshop": "film_workshop",
    "fit": "fit",
    "image-design": "image_design",
    "image-direction": "image_direction",
    "image-review": "image_review",
    "material-atlas": "material_atlas",
    "material-families": "material_families",
    "material-recipe": "material_recipe",
    "model-builder": "model_builder",
    "model-plan": "model_plan",
    "photo-camera": "photo_camera",
    "photo-contour": "photo_contour",
    "photo-mask": "photo_mask",
    "photo-series": "photo_series",
    "production": "production",
    "reference-distance": "reference_distance",
    "render-estimate": "render_estimate",
    "render-job": "render_job",
    "review-rounds": "review_rounds",
    "scene-cache": "scene_cache",
    "scene-test": "scene_test",
    "scene-tools": "scene_tools",
    "shape-study": "shape_study",
    "vision-setup": "vision_setup",
    "volume-map": "volume_map",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool", choices=TOOLS)
    tool = parser.parse_args(sys.argv[1:2]).tool
    sys.argv = ["run_tool.py " + tool, *sys.argv[2:]]
    runpy.run_module(TOOLS[tool], run_name="__main__")


if __name__ == "__main__":
    main()
