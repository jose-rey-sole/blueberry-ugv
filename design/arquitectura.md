# Arquitectura: alternativas y selección provisional

Resumen propio y condensado del diseño de PFC I. No reproduce el informe completo (que no se publica sin
autorización del asesor) ni sus referencias bibliográficas. Todo lo de este documento es **diseño**: no hay
hardware construido.

## 1. Funciones del sistema

Estructura de funciones, sin fijar componentes (siete subfunciones):

| ID | Subfunción |
|---|---|
| F1 | Percibir el entorno y capturar el follaje |
| F2a | Estimar la pose y construir el mapa local |
| F2b | Detectar síntomas (clorosis visible) |
| F3 | Asociar detecciones con la pose y registrarlas |
| F4 | Almacenar y distribuir energía |
| F5 | Soportar y mover el vehículo; seguir la trayectoria |
| F6 | Supervisar y detener (prioridad sobre la planificación) |

El vehículo no recolecta ni transporta material.

## 2. Alternativas

Las tres comparten: cuatro ruedas con tracción diferencial, ROS 2 con Nav2, cámara RGB-D para el follaje,
detección con YOLO, asociación espacial por profundidad y transformaciones de coordenadas, registro local de
observaciones, Jetson Orin Nano, y parada física + mando remoto + supervisor por software. Se diferencian en la
navegación y localización:

| | A · LiDAR 2D | B · Navegación visual | C · LiDAR 3D (seleccionada) |
|---|---|---|---|
| Sensor de entorno | LiDAR 2D + IMU + encoders | Cámara RGB-D + IMU + encoders | LiDAR 3D + IMU + encoders |
| Localización | SLAM Toolbox 2D | SLAM visual RGB-D | SLAM con registro NDT |
| Riesgo principal | Hileras repetitivas y deslizamiento | Iluminación y deriva; personas detectadas solo con la cámara | Costo, consumo e integración del paquete NDT |

Son propuestas de arquitectura, **no tres prototipos construidos**.

## 3. Matriz de decisión

Escala ordinal 1–5, suma ponderada `S_j = Σ w_i · r_ij`. Los pesos salen de los grupos de interés (cada uno aporta
20 % y lo reparte entre los criterios que atiende). Los requisitos legales no se ponderan: actúan como filtros.

| Criterio | Peso | A | B | C |
|---|---:|---:|---:|---:|
| C1 · Ubicación de observaciones | 0,167 | 3 | 2 | 4 |
| C2 · Robustez entre hileras | 0,067 | 3 | 3 | 4 |
| C3 · Seguridad y límites de zona | 0,100 | 4 | 2 | 4 |
| C4 · Convivencia segura y aceptación del personal | 0,167 | 4 | 2 | 5 |
| C5 · Madurez de integración y simulación | 0,200 | 4 | 2 | 3 |
| C6 · Costo de adquisición | 0,067 | 3 | 5 | 1 |
| C7 · Robustez ante las condiciones del sitio | 0,167 | 3 | 2 | 4 |
| C8 · Consumo y residuos | 0,067 | 3 | 4 | 2 |
| **Suma ponderada** | ≈ 1 | **3,47** | **2,40** | **3,63** |

(Los pesos están redondeados a tres decimales y suman 1,002 en la tabla.)

La calificación de costo usa **precios de referencia** de un LiDAR 2D y de uno 3D, sin envío ni impuestos de
importación; se reemplazarán por cotizaciones formales. Varias calificaciones de C (C2, C3, C4 y C8) se asignaron
solo por juicio de ingeniería.

## 4. Sensibilidad

| Escenario | Resultado |
|---|---|
| ±30 % en el peso de un criterio (16 casos) | C gana en los 16 |
| Peso de C5 necesario para que A supere a C | 0,315 (base: 0,200) |
| Sin el criterio C5 | C gana: 3,79 frente a 3,33 de A |
| Peso del costo (C6) necesario para que A supere a C | 0,139 (base: 0,067) |
| ±1 punto en una calificación (45 casos válidos) | C gana en 37, A en 2, empate en 6; B en ninguno |
| −1 punto a las calificaciones de C basadas solo en juicio | **A gana**: 3,47 frente a 3,23 |
| Monte Carlo sobre pesos (10⁵ muestras) | C 77 %, A 23 %, B < 1 % |
| Monte Carlo sobre calificaciones ±1 (10⁵ muestras) | C 61 %, A 36 %, empate 3 % |

## 5. Decisión y compromisos

- **C se adopta como arquitectura provisional de trabajo para PFC I**, sin afirmar que sea superior a A en general.
- Se aceptan mayor costo y consumo a cambio de información 3D y robustez ante sol y polvo.
- Se sacrifica madurez de integración: SLAM Toolbox y Nav2 están más documentados que el registro NDT.
  **Mitigación:** proyectar la nube 3D a un escaneo 2D y usar SLAM Toolbox (alternativa A) sin cambiar el sensor.
  La simulación implementa ambos caminos.
- B se descarta por depender de la cámara para obstáculos, personas y localización.
- **Antes de congelar el diseño:** revisar los pesos con el asesor, obtener cotizaciones formales, verificar los
  filtros con datos de campo y medir la carga de la Jetson. Si C excede los filtros de costo o energía, o su
  integración no puede validarse en simulación en el plazo, se adopta A.

## 6. Subsistemas de la alternativa C

| Subsistema | Función principal |
|---|---|
| Plataforma y tracción | Chasis, cuatro ruedas con tracción diferencial, motores y soporte de sensores |
| Energía y seguridad | Batería, distribución, protecciones, parada física, mando remoto y supervisor por software |
| Localización y navegación | LiDAR 3D (referencia: Livox Mid-360), encoders, IMU, SLAM con registro NDT y seguimiento con Nav2 |
| Percepción foliar | Cámara RGB-D y detector de clorosis visible basado en YOLO |
| Procesamiento embarcado | Jetson Orin Nano: NDT, detección y registro. **Su capacidad de ejecutarlos a la vez debe medirse** |
| Registro e interfaces | Sincronización, transformación espacial, identificación y almacenamiento local de observaciones con mapa |

## 7. Lazos de control (diseño)

- **Lazo externo (en la Jetson):** ruta de Nav2 → Pure Pursuit → velocidades (v, ω) → cinemática inversa.
  La pose estimada proviene del SLAM con LiDAR 3D e IMU.
- **Lazo interno (en el microcontrolador):** control de velocidad de cada rueda con encoders.
  La ley de control de velocidad se fijará en el dimensionamiento (pendiente).

## 8. Modelos para el dimensionamiento (pendiente de resolver)

Cobertura de imágenes y velocidad máxima de inspección, tracción en pendiente, autonomía, vuelco lateral,
terramecánica (rueda-suelo arenoso) y seguimiento de trayectoria. Los cálculos y la selección de componentes
corresponden al dimensionamiento posterior.
