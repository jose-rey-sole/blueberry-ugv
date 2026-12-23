# Requisitos, metas y plan de validación

Resumen propio del diseño de PFC I. Las cifras son **metas y especificaciones preliminares**, no resultados. La
meta orienta el diseño; el rango de aceptación decide si el ensayo cumple.

## 1. Objetivos y su verificación

| Objetivo | Métrica y meta | Cómo se verifica |
|---|---|---|
| OE1 · Requisitos y comparación de alternativas | ≥ 2 alternativas con matriz multicriterio y sensibilidad | Selección de la arquitectura ([`arquitectura.md`](arquitectura.md)) |
| OE2 · Detector de clorosis en imágenes RGB | mAP@0,5 ≥ 0,90 (mínimo 0,85) en 300 imágenes | E1 · prueba independiente |
| OE3 · Modelo CAD del UGV | Envolvente 50 × 38 × 60 cm que pase en el ancho libre T1 | CAD e interferencias |
| OE4 · Navegación interhilera en ROS 2/Gazebo | Error lateral máx. < 0,10 m; 10 de 10 misiones | E2 · simulación |
| OE5 · Interfaces detección–localización | Error espacial P95 ≤ 0,15 m; desfase ≤ 0,03 s | E3–E4 · protocolo para PFC II |

## 2. Indicadores

| Indicador | Meta | Aceptación | Verificación |
|---|---|---|---|
| K1 · mAP@0,5 | ≥ 0,90 | ≥ 0,85 | E1 · IoU 0,5 y AP a 11 puntos |
| K2 · Sensibilidad | ≥ 0,90 | ≥ 0,85 | E1 · VP / (VP + FN) |
| K3 · Precisión | ≥ 0,90 | ≥ 0,85 | E1 · VP / (VP + FP), mismo umbral que K2 |
| K4 · Error lateral máx. en rectas | ≤ 0,08 m | < 0,10 m | E2 · pose de referencia de Gazebo |
| K5 · Misiones completas | 100 % | 10 de 10 | E2 · sin colisión, salida de zona ni rearranque |
| K6 · Error espacial del hallazgo (P95) | ≤ 0,15 m | ≤ 0,20 m | E3 · blancos medidos en el mapa local |
| K7 · Plantas por hora | ≥ Q_req | ≥ Q_req | E7 · Q_req = 60·N_plan/45 |
| K8 · Cobertura de plantas | 100 % | 100 % | E7 · listado previo de la misión |
| K9 · Distancia de parada | ≤ 0,15 m | ≤ 0,25 m | E5 · desde 0,30 m/s |
| K10 · Autonomía útil | ≥ 75 min | ≥ 60 min | E6 · tracción, sensores y cómputo activos |

K1–K3 se miden con 300 imágenes de prueba (150 con clorosis y 150 sin), separadas **por planta** para evitar
fuga de datos. K2 y K3 comparten meta porque omitir una planta y dar una falsa alerta tienen costo similar en el
piloto. Además de mAP@0,5 se reportan precisión, sensibilidad y número de casos; para navegación se conserva el
error máximo además del RMSE.

## 3. Plan de validación (modelo en V)

| Etapa | Ensayos |
|---|---|
| **PFC I · digital** | E1 · detector con 300 imágenes · E2 · 10 misiones en Gazebo · E3–E4 · interfaces con datos de prueba |
| **PFC II · físico** | E5 · parada con carga real · E6 · autonomía con todos los consumos · E7 · campo supervisado frente a la inspección manual |

## 4. Especificaciones preliminares del vehículo (metas de diseño)

| Parámetro | Valor |
|---|---|
| Masa total operativa | ≤ 8,0 kg |
| Envolvente (largo × ancho × alto) | 50 × 38 × 60 cm |
| Despeje mínimo bajo carga | ≥ 8 cm |
| Velocidad máxima operativa | 0,30 m/s |
| Ancho libre requerido en la hilera | ≈ 1,03 m (frente a 1,30 m supuestos en T1) |

Son valores del boceto preliminar; no son restricciones cerradas ni sustituyen mediciones de ancho libre,
pendiente, irregularidad del suelo y radio de giro.

## 5. Supuestos de terreno (T1–T5): por medir

Valores provisionales tomados de referencias de predios de cultivo y **declarados como supuestos hasta medirlos**
en la primera visita técnica al predio, antes de congelar el diseño mecánico.

| ID | Parámetro | Valor supuesto |
|---|---|---|
| T1 | Ancho libre mínimo | ≈ 1,3 m |
| T2 | Pendiente longitudinal | ≤ 5° |
| T3 | Pendiente transversal | ≤ 3° |
| T4 | Espacio de cabecera | 7 m |
| T5 | Separación entre plantas | 0,3–0,8 m |

T1 verifica el paso; T2–T3, la tracción y el vuelco; T4, los giros en CAD y Gazebo; T5 fija N_plan para K7–K8. El
predio, la variedad y la disponibilidad de imágenes de campo **no están confirmados**.

## 6. Restricciones (R-01 a R-13)

Se usan como **referencia de diseño y de pruebas; no se declara certificación.**

- Normas técnicas de referencia: evaluación de riesgos y seguridad de maquinaria (ISO 12100), maquinaria agrícola
  autónoma (ISO 18497), partes de seguridad de sistemas de control (ISO 25119-1), equipo eléctrico y parada
  (IEC 60204-1), grados de protección IP (IEC 60529).
- Marco legal peruano considerado: seguridad y salud en el trabajo (Ley 29783), datos personales en imágenes
  (Ley 29733), residuos de aparatos eléctricos y electrónicos (D.S. 009-2019-MINAM), equipos inalámbricos
  (D.S. 001-2006-MTC), transporte de baterías (D.S. 021-2008-MTC).
- Temas de las restricciones trazables: parada segura, protección ante obstáculos, límite de zona autónoma, deriva
  del SLAM en suelo irregular, asociación espacial, límites del diagnóstico visual, energía, polvo (IP5X–IP6X),
  acceso al predio, privacidad, equipos inalámbricos, residuos electrónicos y bioseguridad.

## 7. Requisitos de interfaz (OE5)

| Requisito | Meta | Aceptación | Verificación |
|---|---|---|---|
| I1 · Desfase temporal máximo entre captura y pose | ≤ 0,03 s | [0; 0,05] s | E3 · comparar el instante de captura con el de la pose usada, sobre una base temporal común (no confundir llegada del mensaje con captura) |
| I2 · Registros completos | 100 % | {100} % | E4 · auditar imagen o referencia, identificador, tiempo, clase o ausencia de detección, confianza, marco y estado de localización; conservar posición válida o estado explícito de «no localizable» |

El diseño distingue la posición del robot de la del follaje observado, conserva la hora de captura y la relación
geométrica cámara–chasis, y evita contar varias veces la misma planta o racimo.
