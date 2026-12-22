"""Local, isolated Three.js contact sheets. Run from repository root."""
import argparse
import base64
import json
import os
from pathlib import Path
import tempfile

from playwright.sync_api import sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets_root", type=Path)
    parser.add_argument("--browser", default="/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge")
    parser.add_argument("--contacts", action="store_true", help="Render desk and stirring clips on all everyday GLBs")
    args = parser.parse_args()
    files = {path.name: path for path in (
        args.assets_root / "assets/avatar3d/johnny_schwarz_alltag.glb",
        args.assets_root / "web/static/avatar3d/animations_library.glb",
        args.assets_root / "web/static/avatar3d/animations.glb",
    )}
    models = sorted((args.assets_root / "assets/avatar3d").glob("*_alltag.glb"))
    if args.contacts:
        if not models:
            raise FileNotFoundError("No everyday GLBs")
        files.update({m.name: m for m in models})
        files["animations_v70.glb"] = args.assets_root / "web/static/avatar3d/animations_v70.glb"
    for path in files.values():
        if not path.is_file():
            raise FileNotFoundError(path)
    output = Path("tmp/gait")
    output.mkdir(exist_ok=True, parents=True)

    def serve(route):
        if route.request.url == "http://127.0.0.1/":
            route.fulfill(body="<body></body>", content_type="text/html")
        elif route.request.url.removeprefix("http://127.0.0.1/") in files:
            route.fulfill(path=files[route.request.url.split("/")[-1]])
        else:
            route.abort()

    script = Path(__file__).with_suffix(".js").read_text(encoding="utf-8")
    views = [(390, 844, None), (800, 1280, None), (1280, 800, None)]
    if args.contacts:
        script = Path(__file__).with_name("check_contacts.js").read_text(encoding="utf-8")
        views = [(480, 540, m.stem.removesuffix("_alltag")) for m in models]
    with tempfile.TemporaryDirectory() as isolated, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.browser, args=["--use-angle=metal"],
                                     env=dict(os.environ, VISIBLE_DATA=isolated))
        for width, height, avatar in views:
            page = browser.new_page(viewport={"width": width, "height": height})
            page.route("**/*", serve)
            page.goto("http://127.0.0.1/")
            for name in ("vendor/three.min", "vendor/GLTFLoader", "avatar3d_layout",
                         "avatar3d", "avatar3d_props", "avatar3d_companion", "avatar3d_apartment"):
                page.add_script_tag(path=f"web/static/{name}.js")
            page.evaluate("m=>{window.__MATEO_PROP_MANIFEST__=m}", json.loads(Path("web/static/avatar3d/prop_bindings.json").read_text()))
            result = page.evaluate(script, avatar)
            path = output / (f"{avatar}-tasks.jpg" if avatar else f"walk-{width}x{height}.jpg")
            path.write_bytes(base64.b64decode(result["image"]))
            print(path, result["contacts" if avatar else "jumps"], flush=True)
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
