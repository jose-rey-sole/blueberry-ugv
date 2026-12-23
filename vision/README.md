# vision: detector de clorosis con imágenes sintéticas

Detector YOLO11n de una clase (`clorosis_visible`, cajas) entrenado y evaluado con **imágenes sintéticas**
capturadas en la simulación. Sirve para probar la cadena detección → ubicación → registro. **No es un detector
validado**: no hay imágenes reales ni etiquetas de un especialista (K1–K3 siguen pendientes).

## Contenido

| Archivo | Función |
|---|---|
| `preparar_datos.sh` | Genera mundos con distintas semillas y captura el dataset sintético en Gazebo |
| `generar_dataset.py` | Captura imágenes y las etiqueta con la verdad de terreno; la visibilidad de cada racimo se comprueba con la imagen de profundidad |
| `entrenar.py` / `entrenar.sh` | Entrena YOLO11n (40 épocas, 640 px) y ejecuta la evaluación |
| `evaluar_detector.py` | AP interpolada de 11 puntos, IoU 0,5, umbral de confianza fijado en validación (máx. F1) y aplicado una vez a la prueba; compara con una línea base de umbral de color HSV |
| `entorno.sh` | Entorno aislado de Python para YOLO |
| `metricas/` | `metricas.json` y `umbral.json` de la corrida del 26/11/2026 |
| `runs_plots/` | Curvas y gráficas generadas por el entrenamiento |
| `requirements.txt` | Versiones con las que se corrió (Python 3.10) |

## Partición de los datos

| Partición | Imágenes | Origen |
|---|---:|---|
| Entrenamiento | 2 000 | 4 mundos generados (semillas 11, 12, 14 y 15) |
| Validación | 400 | otro mundo generado (semilla 13) |
| Prueba | 300 (150 con clorosis, 150 sin; 421 instancias) | mundo de la misión (semilla 7) |

Limitación: todos los mundos usan el mismo generador de plantas y texturas, así que la prueba no es independiente
en el sentido de K1.

## Reproducir

```bash
cd ros2_ws && colcon build --symlink-install && cd ..       # el dataset se captura en Gazebo
python3 -m venv vision/venv_yolo
vision/venv_yolo/bin/pip install -r vision/requirements.txt
bash vision/entrenar.sh        # genera datos si faltan, entrena y evalúa
```

No se verificó la reproducción completa en esta copia (el entrenamiento original se corrió en el árbol de
trabajo original). El resultado esperado es del orden de lo de `metricas/metricas.json`, no idéntico.

## Resultados de la corrida del 26/11/2026 (sintéticas)

| | mAP@0,5 (11 puntos) | Precisión | Sensibilidad | F1 |
|---|---:|---:|---:|---:|
| YOLO11n | 0,900 | 0,888 | 0,924 | 0,906 |
| Línea base HSV | 0,663 | 0,744 | 0,696 | 0,719 |

Más contexto y cautelas en [`../docs/resultados_simulacion.md`](../docs/resultados_simulacion.md).

## Licencia y pesos

Ultralytics se distribuye bajo **AGPL-3.0**. No se incluyen los pesos preentrenados `yolo11n.pt` ni los pesos
entrenados `clorosis.pt`; se obtienen al entrenar.
