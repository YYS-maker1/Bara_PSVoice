# -*- coding: utf-8 -*-
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
from PIL import Image
from psp_screens import img_diff, Screens

sys.stdout.reconfigure(encoding='utf-8')
a = Image.open(sys.argv[1])
b = Image.open(sys.argv[2])
print('diff', img_diff(a, b))
print('kindA', Screens().kind(a)[0], 'kindB', Screens().kind(b)[0])
