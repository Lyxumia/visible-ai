"""Render matched WebKit crops from two local GLB folders, without a live service."""
import argparse
import base64
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
RENDER = """
async ([url, avatar, slot, legs, arms]) => {
  const T = THREE;
  const buf = await (await fetch(url)).arrayBuffer();
  const gltf = await new Promise((ok, err) => c.loader.parse(buf, '', ok, err));
  c._install(gltf, avatar, slot, false);
  c.root.position.set(0, 0, 0);
  const pictures = {};
  function shoot(id, x, y, width, dx, dy) {
    const h = width * 360 / 520;
    const cam = new T.OrthographicCamera(-width/2, width/2, h/2, -h/2, 0.01, 6);
    cam.position.set(x+dx, y+dy, 1);
    cam.lookAt(x, y, 0);
    c.renderer.render(c.scene, cam);
    pictures[id] = c.canvas.toDataURL().split(',')[1];
  }
  if (arms) {
    shoot('arm_left', 0.334, 1.359, 0.481, 0.02, 0.04);
    shoot('arm_right', -0.334, 1.359, 0.481, -0.02, 0.04);
    return pictures;
  }
  if (legs) {
    shoot('calf', 0.118, 0.32, 0.32, 0.23, 0);
    return pictures;
  }
  shoot('rest', 0.185, 1.44, 0.245, 0.65, -0.65);
  for (const side of ['L','R']) {
    const bone = c.bones['b__'+side+'_UpperArm__'];
    const parent = bone.parent.getWorldQuaternion(new T.Quaternion());
    const turn = new T.Quaternion().setFromAxisAngle(new T.Vector3(0,0,1), side === 'L' ? 0.91 : -0.91);
    bone.quaternion.premultiply(parent.clone().invert().multiply(turn).multiply(parent));
  }
  shoot('left', 0.195, 1.48, 0.245, 0.65, -0.65);
  shoot('right', -0.195, 1.48, 0.245, -0.65, -0.65);
  return pictures;
}
"""


def compare(browser, avatar, slot, legs, args):
    page = browser.new_page()
    files = {f'/{key}': folder / f'{avatar}_{slot}.glb'
             for key, folder in [('before', args.before), ('after', args.after)]}

    def serve(route):
        path = urlparse(route.request.url).path
        if path == '/':
            route.fulfill(body='<canvas></canvas>', content_type='text/html')
        elif path in files:
            route.fulfill(path=files[path], content_type='model/gltf-binary')
        else:
            route.abort()

    page.route('http://localhost/**', serve)
    page.goto('http://localhost/')
    for script in ('vendor/three.min.js', 'vendor/GLTFLoader.js', 'avatar3d.js'):
        page.add_script_tag(path=ROOT / 'web/static' / script)
    page.evaluate("""() => {
      Avatar3DClient.prototype._loadAnims = () => Promise.resolve();
      window.c = new Avatar3DClient(document.querySelector('canvas'), {error: console.error});
      c.renderer.setSize(520,360);
      c.renderer.setClearColor(0x454954,1);
      for (const group of Object.values(c.sceneGroups)) group.visible = false;
    }""")
    for url in files:
        images = page.evaluate(RENDER, [url, avatar, slot, legs, args.arms])
        for view, data in images.items():
            dest = args.output / f'{avatar}_{slot}_{view}_{url[1:]}.png'
            dest.write_bytes(base64.b64decode(data))
    page.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('before', 'after', 'output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--arms', action='store_true',
                        help='Compare both upper arms in every outfit')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    models = sorted(args.before.glob('*_sport.glb'))
    if len(models) != 8:
        parser.error('Expected eight sport models')
    with sync_playwright() as pw:
        browser = pw.webkit.launch()
        for model in models:
            avatar = model.stem.removesuffix('_sport')
            if args.arms:
                for slot in ('basis', 'alltag', 'sport', 'nude'):
                    compare(browser, avatar, slot, False, args)
                continue
            compare(browser, avatar, 'sport', False, args)
            if avatar in ('jannik_schumann', 'matthias_schweighoefer'):
                for slot in ('basis', 'alltag', 'sport', 'nude'):
                    compare(browser, avatar, slot, True, args)
        browser.close()


if __name__ == '__main__':
    main()
