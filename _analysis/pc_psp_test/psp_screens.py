# -*- coding: utf-8 -*-
"""Screen-kind classifier for PPSSPP using normalized grayscale thumbnails.

Menu screens (title, title_menu, furoku, matrix, group_list) are compared to
reference images in refs/; anything that does not match a menu reference is
treated as a scene.  References are captured with the exact same client-area
capture as the driver, so the comparison is stable across runs.
"""
import os
import glob
import numpy as np
from PIL import Image

BASE = os.path.dirname(__file__)
REF_DIR = os.path.join(BASE, "refs")
SIZE = (64, 36)
MENU_KINDS = ("notice", "opening", "title", "title_menu", "furoku", "matrix", "group_list")


def _vec(img):
    g = img.convert("L").resize(SIZE, Image.BILINEAR)
    a = np.asarray(g, dtype=np.float32).ravel()
    a = a - a.mean()
    n = np.linalg.norm(a)
    return a / (n + 1e-6)


def load_refs(REF_DIR=REF_DIR):
    refs = {}
    for p in sorted(glob.glob(os.path.join(REF_DIR, "*.png"))):
        base = os.path.splitext(os.path.basename(p))[0]
        kind = base.split("__")[0]
        if kind not in MENU_KINDS:
            continue
        try:
            im = Image.open(p).convert("RGB")
        except Exception:
            continue
        refs.setdefault(kind, []).append(_vec(im))
    return refs


def img_diff(img1, img2, size=(320, 180), thresh=28):
    """Rough difference between two frames (for detecting a cursor move)."""
    a = np.asarray(img1.convert("L").resize(size, Image.BILINEAR), dtype=np.int16)
    b = np.asarray(img2.convert("L").resize(size, Image.BILINEAR), dtype=np.int16)
    d = np.abs(a - b)
    return {"mad": float(d.mean()), "changed_px": int((d > thresh).sum()),
            "max": int(d.max())}


class Screens:
    def __init__(self, ref_dir=REF_DIR):
        self.refs = load_refs(ref_dir)

    def scores(self, img):
        v = _vec(img)
        out = {}
        for k, vs in self.refs.items():
            out[k] = max(float(np.dot(v, r)) for r in vs)
        return out

    def kind(self, img, margin=0.02, threshold=0.72):
        sc = self.scores(img)
        if not sc:
            return "scene", {}
        best_k = max(sc, key=sc.get)
        best = sc[best_k]
        if best >= threshold:
            return best_k, sc
        return "scene", sc

    def is_list(self, img, threshold=0.72):
        k, sc = self.kind(img)
        return k == "group_list"

    def save_ref(self, kind, img, tag=""):
        os.makedirs(REF_DIR, exist_ok=True)
        name = kind + ("__" + tag if tag else "") + ".png"
        img.save(os.path.join(REF_DIR, name))
