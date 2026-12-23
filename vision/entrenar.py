#!/usr/bin/env python3
"""Entrena YOLO11n (una clase: clorosis_visible) con el dataset sintetico."""
import os, shutil
from ultralytics import YOLO

Y = os.path.dirname(os.path.abspath(__file__))
if __name__ == '__main__':
    os.chdir(Y)
    m = YOLO('yolo11n.pt')
    r = m.train(data=f'{Y}/dataset/clorosis.yaml', epochs=40, imgsz=640, batch=32, seed=7, workers=8,
                hsv_h=0.01, hsv_s=0.5, hsv_v=0.4, project=f'{Y}/runs', name='clorosis', exist_ok=True, plots=True)
    os.makedirs(f'{Y}/modelo', exist_ok=True)
    shutil.copy(m.trainer.best, f'{Y}/modelo/clorosis.pt')
    print('modelo guardado en', f'{Y}/modelo/clorosis.pt')
