# Resultados preliminares en simulación

> **Leer primero.** Son resultados de **simulación** en Gazebo Classic: suelo plano y rígido, plantas generadas
> por código, LiDAR aproximado, pose de referencia del simulador. **No validan desempeño en campo** y **no
> demuestran el cumplimiento de metas**. Se listan **todas** las corridas guardadas, no solo las favorables.

Datos crudos de este documento: [`resultados_simulacion/`](resultados_simulacion/).

## 1. Navegación y SLAM

Ruta: serpentina por los pasillos del mundo simulado. Error de pose SLAM y de odometría (EKF) contra la pose real
de Gazebo; error lateral respecto de la ruta de referencia, separado en rectas y giros. Valores en metros.

| Corrida | Método | Avance de la ruta | RMSE pose SLAM | RMSE odometría EKF | Error lateral máx. en rectas | Error lateral máx. en giros |
|---|---|---:|---:|---:|---:|---:|
| 26/11 10:10 | NDT | 100 % | 0,033 | 0,066 | 0,050 | 0,079 |
| 26/11 10:16 | SLAM Toolbox | 100 % | 0,018 | 0,060 | 0,034 | 0,073 |
| 26/11 10:25 | NDT | 23 % | 0,009 | 0,001 | 0,027 | sin datos |
| 26/11 10:27 | NDT | 100 % | 0,017 | 0,037 | 0,064 | 0,088 |
| 26/11 10:47 | NDT | 100 % | 0,042 | 0,048 | 0,062 | 0,094 |
| 29/11 18:54 | NDT | 17 % | 0,009 | 0,002 | 0,026 | sin datos |
| 29/11 18:58 | NDT | 59 % | 0,046 | 0,070 | 0,062 | 0,079 |

Lectura y cautelas:

- Hay **4 corridas completas** (100 %) y **3 incompletas**. El motivo de que se detuvieran no está documentado en
  los archivos; no se verificó.
- En las corridas completas el error lateral máximo en rectas fue de 0,034 a 0,064 m, por debajo de 0,10 m. Eso
  **no cumple K4/K5**: la meta exige la serie de 10 misiones sin colisión, salida de zona ni rearranque, y aquí no
  se contaron colisiones ni intervenciones.
- El tamaño de muestra (`n`) de cada corrida varía (de 1 983 a 6 864 en las completas) y la causa no está
  documentada; las corridas no son perfectamente comparables entre sí.
- Los errores en giros llegan hasta 0,094 m, cerca de 0,10 m; el indicador K4 aplica solo a
  rectas, pero los giros se reportan por separado.
- Con una corrida por método no se puede afirmar que un método sea mejor que el otro.

## 2. Detector de clorosis (imágenes sintéticas)

YOLO11n de una clase (`clorosis_visible`), entrenado 40 épocas con 2 000 imágenes de cuatro mundos generados
(semillas 11, 12, 14 y 15); validación con 400 imágenes de otro mundo (13); prueba con 300 imágenes (150 con
clorosis y 150 sin) del mundo de la misión. Umbral de confianza fijado en validación (0,132) y aplicado una sola vez
a la prueba. IoU 0,5.

| | mAP@0,5 (AP a 11 puntos) | Precisión | Sensibilidad | F1 | VP / FP / FN |
|---|---:|---:|---:|---:|---|
| YOLO11n | 0,900 | 0,888 | 0,924 | 0,906 | 389 / 49 / 32 |
| Línea base HSV (umbral de color) | 0,663 | 0,744 | 0,696 | 0,719 | 293 / 101 / 128 |

Con la AP de 101 puntos que reporta Ultralytics por defecto, el mAP@0,5 de YOLO11n es 0,962; el protocolo del
proyecto usa 11 puntos.

Cautelas:

- Son imágenes **sintéticas**. Todas provienen del mismo generador de plantas y texturas, de modo que la prueba no
  es independiente en el sentido de K1; el valor es probablemente optimista.
- **No sustituye a K1–K3**, que se medirán con imágenes reales etiquetadas por un especialista.
- Las gráficas del entrenamiento están en [`../vision/runs_plots/`](../vision/runs_plots/).

## 3. Ubicación de hallazgos (K6 en simulación)

El mundo tiene 61 racimos con clorosis; 46 son observables desde los pasillos. Un hallazgo se confirma con 3
observaciones y se compara con la posición real del racimo (el error se mide en 2D).

| | NDT (26/11 10:11) | SLAM Toolbox (26/11 10:16) |
|---|---:|---:|
| Racimos observables encontrados | 46 / 46 | 46 / 46 |
| Hallazgos confirmados | 75 | 71 |
| Hallazgos sin racimo a menos de 0,5 m (falsos o duplicados) | 18 | 14 |
| Error 2D de los emparejados (n = 57): mediana | 0,036 m | 0,022 m |
| Error 2D de los emparejados: P95 | 0,182 m | 0,150 m |
| Error 2D de los emparejados: máximo | 0,234 m | 0,189 m |
| Latencia mediana de YOLO | 4,5 ms | 4,5 ms |

Cautelas:

- La mayoría de los hallazgos sin pareja son **duplicados** del mismo racimo; la fusión está pendiente de ajuste.
- K6 se medirá en el protocolo E3 con blancos medidos en el mapa local; este valor es de simulación.
- La latencia se midió en la PC de desarrollo; **no se midió en la Jetson Orin Nano**.
- Solo dos de las corridas tienen resumen de hallazgos en este repositorio; las demás no se resumieron.

## 4. Supuestos de la simulación

Ver [`../ros2_ws/README.md`](../ros2_ws/README.md#supuestos-de-la-simulación-no-están-en-el-cad).
