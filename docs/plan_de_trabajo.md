# Plan de trabajo

Tomado del cronograma del proyecto actualizado el 29/11/2026 (semanas S1–S16 de PFC I 2026-2 y una columna para
PFC II). Los estados no se actualizaron después de esa fecha.

## PFC I (2026-2)

| ID | Actividad | Objetivo | Estado | Evidencia o nota |
|---|---|---|---|---|
| 1.1 | Requisitos K1–K10, T1–T5 y restricciones R-01 a R-13 | OE1 | Hecho | Informe P3 (no publicado) |
| 1.2 | Matriz de decisión y selección de la alternativa C | OE1 | Hecho | [`design/arquitectura.md`](../design/arquitectura.md) |
| 1.3 | Cotizaciones formales y medición de T1–T5 | OE1 | **Pendiente** | Requiere visita al predio |
| 2.1 | Protocolo de evaluación E1 (300 imágenes) | OE2 | Hecho | [`design/requisitos_y_metas.md`](../design/requisitos_y_metas.md) |
| 2.2 | Detector YOLO11n con imágenes sintéticas | OE2 | Hecho | [`vision/`](../vision/) (simulación del 26/11/2026) |
| 2.3 | Imágenes reales, etiquetado con especialista y evaluación E1 | OE2 | **Pendiente** | — |
| 3.1 | Boceto CAD y ficha técnica preliminar | OE3 | Hecho | `design/requisitos_y_metas.md` |
| 3.2 | Dimensionamiento y CAD de detalle | OE3 | En curso | Las mallas del ensamblaje se usan en la simulación |
| 4.1 | Simulación ROS 2 / Gazebo: SLAM y navegación | OE4 | Hecho | [`ros2_ws/`](../ros2_ws/) |
| 4.2 | Serie de 10 misiones (E2, K4–K5) | OE4 | En curso | 4 recorridos completos de la ruta |
| 5.1 | Definición de interfaces I1–I2 e indicador K6 | OE5 | Hecho | `design/requisitos_y_metas.md` |
| 5.2 | Ubicación de hallazgos en simulación (K6) | OE5 | En curso | Falta ajustar la fusión de duplicados |

## PFC II (periodo por confirmar)

| ID | Actividad | Estado |
|---|---|---|
| 6.1 | Construcción e integración física | Pendiente |
| 6.2 | Calibración y validación supervisada en campo (ensayos E5–E7) | Pendiente |

## Hitos del curso

| Hito | Semana | Estado en el cronograma |
|---|---|---|
| Entregable P1 / presentación de la semana 5 | S5 | Por confirmar |
| Entregable P6 | S8 | Por confirmar |
| Entregable P2 | S9 | Por confirmar |
| Avance de especificaciones | S11 | Hecho |
| Entregable P3: informe y presentación | S15 | Por confirmar (confirmar envío a Canvas) |
| Entregable P4 | S16 | Por confirmar |
| Presentación final | S16 | Por confirmar |

## Riesgos conocidos del plan

- El acceso al predio y a un especialista agronómico **no está confirmado**; de él dependen 1.3 y 2.3.
- Si la alternativa C excede los filtros de costo o energía, o no puede validarse en simulación en el plazo, se
  adopta la alternativa A (respaldo).
- Un resultado desfavorable en un ensayo obliga a revisar el requisito o el diseño, conservando la versión y la
  evidencia del cambio.
