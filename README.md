# UGV autónomo para detectar clorosis en arándanos

**ROS 2 · Gazebo · SLAM con NDT · Nav2 · YOLO11** — Proyecto Final de Ingeniería Mecatrónica, UTEC (2026-2)

Un vehículo terrestre pensado para recorrer sin GPS los pasillos de un cultivo de arándano, detectar clorosis en
el follaje y registrar dónde está cada hallazgo.

![Misión en simulación: vehículo en Gazebo, mapa SLAM en RViz y detección de clorosis](media/demo_simulacion.gif)

*Simulación en Gazebo, video acelerado: recorrido del vehículo, mapa de SLAM en RViz y detector YOLO11n.*

| | |
|---|---|
| ![Pasillo simulado](media/pasillo_simulado.png) | ![Plantas simuladas con clorosis](media/plantas_simuladas_clorosis.png) |
| Mundo de arándanos generado por código | Brotes con clorosis en posiciones conocidas |

## Lo principal

- **Simulación completa en ROS 2 Humble + Gazebo:** vehículo con mallas del CAD, 4 hileras de 14 m y misión autónoma en serpentina.
- **Front-end NDT propio en C++** con LiDAR 3D, comparado con SLAM Toolbox: RMSE de pose de 0,017–0,042 m (NDT) y 0,018 m (Toolbox).
- **Detector YOLO11n** entrenado con 2 000 imágenes sintéticas etiquetadas automáticamente: mAP@0,5 de 0,900 frente a 0,663 de una línea base por color.
- **Mapa de hallazgos:** 46 de 46 racimos observables encontrados (quedan duplicados por fusionar).

> **Estado:** en desarrollo. El diseño fue sustentado con mención sobresaliente. Los resultados son **de simulación**
> y con imágenes sintéticas: todavía no hay robot construido ni pruebas de campo.

![Trayectorias y mapas en simulación](media/trayectorias_y_mapas_simulacion.png)

## Problema

La clorosis en el follaje del arándano se revisa hoy sin registros repetibles ni ubicables: el técnico no
siempre puede volver al lugar exacto de un hallazgo ni comparar recorridos. Este proyecto plantea la pregunta de
ingeniería: **¿cómo diseñar un UGV que detecte clorosis visible y navegue sin GPS entre hileras de arándano?**

Alcance delimitado:

- Se detecta **clorosis visible** en el follaje que se ve desde el pasillo. No se identifica la causa
  (deficiencia nutricional, patógeno) ni se prescribe tratamiento; una predicción negativa solo habla del follaje
  efectivamente visible.
- Se busca **operar sin dependencia continua de GPS/RTK**. Es una condición de diseño, no una afirmación de que
  la señal satelital sea deficiente en todo cultivo.
- En PFC I el resultado es un **mapa local** (pose SLAM), no coordenadas geográficas. La georreferenciación
  global requiere vincular el mapa a referencias externas y queda para una etapa posterior.
- Cultivo, variedad, predio y ancho entre hileras **no están confirmados**; los valores de terreno usados son
  supuestos de diseño hasta medirlos.

## Objetivos

**Objetivo general.** Diseñar y evaluar, a nivel de módulos, un sistema UGV para monitorear síntomas visibles de
clorosis en arándanos mediante percepción en imágenes y navegación interhilera simulada sin dependencia continua
de GPS/RTK.

| | Objetivo específico |
|---|---|
| OE1 | Definir requisitos y restricciones y comparar al menos dos alternativas de percepción y navegación con criterios explícitos. |
| OE2 | Desarrollar y evaluar un detector de clorosis en imágenes RGB, con etiquetas revisadas por un especialista y partición de prueba independiente. |
| OE3 | Elaborar un modelo CAD del UGV (dimensiones, disposición de componentes, montaje de sensores). |
| OE4 | Implementar y evaluar la navegación interhilera en ROS 2/Gazebo, reportando por separado rectas, giros, finalización de rutas e intervenciones. |
| OE5 | Especificar las interfaces de tiempo, coordenadas y datos entre detección y localización, y un protocolo de validación en campo para PFC II. |

Objetivos completos y su verificación: [`design/requisitos_y_metas.md`](design/requisitos_y_metas.md).

## Arquitectura

Arquitectura provisional de trabajo (alternativa C). Verde: bloque de software que **sí corre en simulación**
(en una PC, no en la Jetson). Gris: **solo diseño**, sin implementación.

```mermaid
flowchart LR
  subgraph SEN["Sensores"]
    L["LiDAR 3D"]
    I["IMU"]
    E["Encoders de rueda"]
    C["Cámara RGB-D"]
  end
  subgraph JET["Cómputo embarcado: Jetson Orin Nano con ROS 2"]
    EKF["EKF: odometría + IMU"]
    SLAM["SLAM con registro NDT"]
    NAV["Nav2: planificación y Pure Pursuit"]
    YOLO["Detector YOLO de clorosis"]
    REG["Registro de observaciones: hallazgo + pose"]
  end
  MCU["Microcontrolador y drivers"]
  MOT["4 motores, tracción diferencial"]
  STOP["Parada física, mando remoto y supervisor"]
  OUT["Mapa local de observaciones para el técnico"]

  L --> SLAM
  I --> EKF
  E --> EKF
  EKF --> SLAM
  SLAM --> NAV
  NAV --> MCU
  MCU --> MOT
  STOP -. prioridad .-> MCU
  C --> YOLO
  C --> REG
  YOLO --> REG
  SLAM --> REG
  REG --> OUT

  classDef sim fill:#d9f2d9,stroke:#2e7d32,color:#000
  classDef dis fill:#e6e6e6,stroke:#777,color:#000
  class L,I,E,C,EKF,SLAM,NAV,YOLO,REG sim
  class MCU,MOT,STOP,OUT dis
```

Elección y compromisos (detalle en [`design/arquitectura.md`](design/arquitectura.md)):

- Se compararon tres alternativas que difieren en cómo navegan: **A** LiDAR 2D + SLAM Toolbox, **B** navegación
  visual RGB-D, **C** LiDAR 3D + registro NDT. Comparten plataforma de cuatro ruedas con tracción diferencial,
  cámara RGB-D con YOLO, Nav2 y Jetson Orin Nano.
- La matriz multicriterio dio **C = 3,63**, **A = 3,47**, **B = 2,40**. La ventaja de C es moderada y depende de
  calificaciones por juicio de ingeniería y de precios de referencia, por lo que **C es una selección
  provisional**. La alternativa A queda como respaldo: la nube 3D puede proyectarse a un escaneo 2D sin cambiar
  de sensor.
- En la simulación se implementaron ambos caminos (SLAM Toolbox y NDT) para poder comparar.

## Resultados preliminares en simulación

Todo lo siguiente sale de **simulación** con suelo plano y rígido, plantas modeladas por código y un LiDAR que
solo aproxima al sensor de referencia. **No valida desempeño en campo** y **no demuestra que se alcancen las
metas**. Tablas completas, todas las corridas y limitaciones: [`docs/resultados_simulacion.md`](docs/resultados_simulacion.md).

- **Navegación y SLAM** (4 corridas completas de la ruta, 26/11/2026; error de pose SLAM, RMSE): 0,017–0,042 m
  con NDT y 0,018 m con SLAM Toolbox. Error lateral máximo en rectas: 0,034–0,064 m. Hubo además 3 corridas
  incompletas (17 %, 23 % y 59 % de la ruta).
- **Detector** (YOLO11n, 300 imágenes sintéticas de prueba): mAP@0,5 de 0,900 (AP a 11 puntos), precisión 0,888,
  sensibilidad 0,924. Las imágenes provienen del mismo generador de plantas y texturas que las de entrenamiento,
  por lo que el valor probablemente es optimista y **no sustituye a K1**.
- **Ubicación de hallazgos:** se encuentran 46/46 racimos observables, pero hay hallazgos duplicados (14–18 sin
  pareja a 0,5 m); la fusión está pendiente de ajuste.

![Modelo del vehículo en Gazebo](media/robot_simulado.png)

*Modelo del vehículo en simulación, con mallas exportadas del CAD (sensores y masas son supuestos).*

![Detecciones sobre imágenes sintéticas](media/detector_validacion_sintetica.jpg)

*Detecciones del modelo sobre imágenes sintéticas de validación.*

## Metas (no son resultados)

Son especificaciones preliminares de diseño. «Aceptación» es el mínimo con el que se daría por cumplido el
indicador en su ensayo previsto. Ninguno está medido todavía en las condiciones que exige su ensayo.

| Indicador | Meta | Aceptación | Ensayo previsto | ¿Medido en las condiciones del ensayo? |
|---|---|---|---|---|
| K1 · mAP@0,5 del detector | ≥ 0,90 | **≥ 0,85** | E1: 300 imágenes reales, etiquetadas por un especialista | **No.** Solo existe un valor sobre imágenes sintéticas (no cuenta). |
| K4 · error lateral máximo en rectas | ≤ 0,08 m | **< 0,10 m** | E2: simulación, contra la pose real de Gazebo | **Parcial.** Hay corridas sueltas; falta la serie de 10 misiones. Ver resultados. |
| K5 · misiones completas | 100 % | 10 de 10 | E2 | **No.** Hay 4 corridas completas de la ruta, sin conteo de colisiones. |
| K6 · error espacial del hallazgo (P95) | ≤ 0,15 m | ≤ 0,20 m | E3: blancos medidos en el mapa local | **No** en campo. Hay valores en simulación. |

Los diez indicadores (K1–K10) y sus ensayos están en [`design/requisitos_y_metas.md`](design/requisitos_y_metas.md).

## Cómo correr la simulación

Requisitos: Ubuntu 22.04, ROS 2 Humble, Gazebo Classic 11, `nav2_bringup`, `slam_toolbox`,
`robot_localization`, PCL. Verificado solo compilando y arrancando en modo sin interfaz; ver límites en
[`ros2_ws/README.md`](ros2_ws/README.md).

```bash
git clone https://github.com/jose-rey-sole/blueberry-ugv.git
cd blueberry-ugv/ros2_ws && colcon build --symlink-install
bash correr.sh ndt yolo:=false mision:=true      # sin detector (no hay pesos en el repositorio)
```

El detector necesita generar el dataset sintético y entrenar (`vision/entrenar.sh`); ver
[`vision/README.md`](vision/README.md).

## Plan de trabajo

Resumen; cronograma completo con estados en [`docs/plan_de_trabajo.md`](docs/plan_de_trabajo.md)
(estados tomados del cronograma actualizado el 29/11/2026).

| Etapa | Contenido | Estado |
|---|---|---|
| PFC I · diseño | Requisitos, alternativas, selección, indicadores, boceto CAD | Hecho (sustentado) |
| PFC I · simulación | SLAM, navegación, detector sintético, ubicación de hallazgos | En curso |
| PFC I · pendientes | Cotizaciones y medición del terreno, imágenes reales con especialista, serie de 10 misiones, CAD de detalle | Pendiente / en curso |
| PFC II · físico | Construcción e integración, calibración, validación supervisada en campo frente a la inspección manual | Pendiente (periodo por confirmar) |

## Estructura del repositorio

```text
blueberry-ugv/
├── README.md
├── docs/                        estado, resultados de simulación, plan de trabajo
│   └── resultados_simulacion/   resúmenes y CSV de error de las corridas
├── design/                      arquitectura, requisitos y metas (resumen del diseño)
├── ros2_ws/                     paquete ROS 2 Humble `ugv_arandano` (simulación)
│   ├── correr.sh
│   └── src/ugv_arandano/        launch, URDF, mundo, mallas, SLAM NDT, nodos, configuración
├── vision/                      detector YOLO sobre imágenes sintéticas (scripts y métricas)
└── media/                       capturas y gráficos de la simulación
```

## Licencias y terceros

- **Licencia del código: sin definir.** No se incluye archivo `LICENSE`.
- El detector usa **Ultralytics (AGPL-3.0)**; esto puede condicionar la licencia de lo que dependa de él.
  Los pesos preentrenados `yolo11n.pt` y los pesos entrenados **no se incluyen**.
- Software de terceros utilizado (no incluido): ROS 2 Humble, Gazebo Classic, Nav2, SLAM Toolbox,
  robot_localization, PCL, PyTorch, OpenCV.
- Los modelos de plantas y texturas se **generan por código** (`worlds/generar_plantas.py`); el LiDAR del URDF
  solo toma como referencia las características del Livox Mid-360, sin usar modelos del fabricante.
- No se incluyen datos de campo, imágenes reales, datos de terceros, el informe completo ni el archivo CAD fuente.

## Equipo

Thomas Flores Baltodano · [José Rey Solé](https://github.com/jose-rey-sole) · Marcelo Mariños Herrera

El trabajo se repartió por igual entre los tres. Las áreas donde más me involucré fueron el detector YOLO, el SLAM
y las simulaciones del prototipo. *(José Rey Solé)*

**Asesor:** Iván Yupanqui Tello · Lima, Perú.
