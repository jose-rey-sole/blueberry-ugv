# Estado del proyecto: diseñado, prototipado y pendiente

Fuentes: informe de diseño P3 (22/11/2026), cronograma del proyecto (actualizado el 29/11/2026) y el código y los
resultados de este repositorio. Los estados del cronograma no se actualizaron después del 29/11/2026.

Regla de lectura: **«prototipado» significa «funciona en simulación»**. Ninguna fila implica hardware construido.

## 1. Diseñado (sustentado en PFC I)

| Elemento | Resumen | Dónde verlo |
|---|---|---|
| Requisitos, restricciones y supuestos de terreno | Indicadores K1–K10, supuestos T1–T5, restricciones R-01 a R-13 (normas y leyes usadas como referencia de diseño; no se declara certificación). | [`design/requisitos_y_metas.md`](../design/requisitos_y_metas.md) |
| Alternativas y selección | Tres alternativas (A, B, C), matriz multicriterio, análisis de sensibilidad, selección provisional de C con A como respaldo. | [`design/arquitectura.md`](../design/arquitectura.md) |
| Plan de validación | Ensayos E1–E7 repartidos entre PFC I (digital) y PFC II (físico). | [`design/requisitos_y_metas.md`](../design/requisitos_y_metas.md) |
| Boceto CAD y ficha técnica preliminar | Envolvente ≈ 50 × 38 × 60 cm, masa ≤ 8,0 kg, velocidad máx. 0,30 m/s, despeje ≥ 8 cm (metas de diseño). | `design/requisitos_y_metas.md`. El archivo CAD fuente **no** se incluye. |

## 2. Prototipado solo en simulación

| Elemento | Qué hay | Evidencia en el repositorio | Límites |
|---|---|---|---|
| Modelo del vehículo | URDF con mallas de carrocería y rueda exportadas del CAD; cuatro ruedas, LiDAR 3D, dos cámaras RGB-D e IMU simulados. | `ros2_ws/src/ugv_arandano/urdf`, `meshes` | Masas, sensores y fricción son **supuestos**. El LiDAR aproxima al sensor de referencia, no reproduce su patrón de barrido. |
| Mundo de arándanos | 4 hileras de 14 m, plantas en maceta generadas por código, racimos con clorosis en posiciones conocidas y distractores. | `ros2_ws/src/ugv_arandano/worlds`, `meshes/plantas` | Proporciones supuestas, no medidas de campo. Suelo plano y rígido. |
| Localización y SLAM | SLAM Toolbox 2D y un front-end NDT propio (sin cierre de bucle, 2D: x, y, yaw) con EKF de odometría e IMU. | `config/`, `src/ndt_slam.cpp`, `src/nube_a_scan.cpp` | El mapa empieza en la pose de aparición. NDT es solo front-end. |
| Navegación | Nav2 con Regulated Pure Pursuit y una misión que recorre los pasillos en serpentina. | `config/nav2.yaml`, `scripts/mision.py` | Misión de una ruta fija. |
| Evaluación de navegación | Error de pose y error lateral contra la pose real de Gazebo, en rectas y giros. | `scripts/evaluar.py`, `docs/resultados_simulacion/` | Referencia disponible solo en simulación. |
| Detector de clorosis | YOLO11n de una clase entrenado con 2 000 imágenes sintéticas (validación 400, prueba 300), con línea base HSV. | `vision/` | Imágenes sintéticas: **no sirven como K1–K3**. |
| Registro de hallazgos | Un hallazgo se confirma con 3 observaciones; fusión a menos de 0,22 m; alcance 2,5 m; evaluación del error 2D (K6 en simulación). | `scripts/detector.py`, `scripts/evaluar_hallazgos.py` | Aparecen duplicados; la fusión está pendiente de ajuste. |

## 3. Pendiente

| Elemento | Motivo / requisito | Etapa |
|---|---|---|
| Medición de terreno (T1–T5) y cotizaciones formales | Requiere visita al predio; los valores actuales son supuestos. | PFC I |
| Imágenes reales, etiquetado con especialista y ensayo E1 | Sin esto no hay K1–K3 reales. Falta acceso a imágenes de campo y a un especialista. | PFC I |
| Serie de 10 misiones simuladas (K4–K5) | Hay 4 corridas completas, sin conteo de colisiones ni de intervenciones. | PFC I |
| Ajuste de la fusión de duplicados | Afecta la ubicación de hallazgos (K6). | PFC I |
| Dimensionamiento y CAD de detalle | Estabilidad, tracción, estructura, batería y consumo; en curso. | PFC I |
| Medición de la carga de la Jetson | El detector y el SLAM no se ejecutaron en la Jetson. | PFC I / II |
| Construcción e integración física | Chasis, electrónica, parada física, mando remoto, supervisor. | PFC II |
| Calibración y validación supervisada en campo | Comparación con la inspección manual. | PFC II |
| Georreferenciación global | Requiere vincular el mapa local a referencias externas y medir su error. | Posterior |

## 4. Lo que no se afirma

- No hay robot construido, ni prueba mecánica, eléctrica o de campo.
- No hay datos ni imágenes de campo en este repositorio.
- No se demostró el cumplimiento de ninguna meta (K1–K10) en las condiciones de su ensayo.
- No se midió el desempeño en la Jetson Orin Nano.
