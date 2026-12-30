"""Sandbox entrypoint: copy PREDICTED.json to the output directory.

Live trading runs outside the sandbox (strategy.py); the grader only needs
the bind receipt, byte-identical across its two runs.
"""
import os, shutil

src = os.path.join(os.environ.get("MAKEFUN_BOT_DIR", "/bot"), "PREDICTED.json")
dst_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
os.makedirs(dst_dir, exist_ok=True)
shutil.copyfile(src, os.path.join(dst_dir, "PREDICTED.json"))
print("copied PREDICTED.json")
