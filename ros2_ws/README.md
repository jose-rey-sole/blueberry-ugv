# ros2_ws: simulación del UGV en ROS 2 Humble + Gazebo Classic

Paquete `ugv_arandano`. Es una **simulación**: no hay robot físico ni firmware. Aquí corre el software de
localización, navegación y detección contra un mundo simulado.

## Compilar y correr

Requisitos: Ubuntu 22.04, ROS 2 Humble, Gazebo Classic 11, `nav2_bringup`, `slam_toolbox`, `robot_localization`,
`xacro`, `gazebo_ros`, `pcl_conversions`, `tf2_eigen`.

```bash
cd ros2_ws
colcon build --symlink-install
bash correr.sh toolbox                    # SLAM Toolbox 2D (alternativa A)
bash correr.sh ndt                        # LiDAR 3D + NDT (alternativa C)
bash correr.sh ndt mision:=true           # además recorre solo los pasillos
```

`correr.sh` define `UGV_HOME` como la carpeta que contiene a `ros2_ws` (se puede fijar a mano). Los resultados y los
mapas se guardan en `$UGV_HOME/results` (ignorado por git).

Argumentos: `gui:=false`, `rviz:=false`, `nav:=false`, `evaluar:=false`, `yolo:=false`, `ordenar:=false`,
`trocha_efectiva:=0.47`.

- **Sin el detector:** use `yolo:=false`. El repositorio **no incluye pesos**; para activar el detector hay que
  generar el dataset sintético y entrenar (ver [`../vision/README.md`](../vision/README.md)).
- Sin misión se puede manejar con «2D Goal Pose» en RViz o con
  `ros2 run teleop_twist_keyboard teleop_twist_keyboard`.
- Guardar el mapa: `ros2 run nav2_map_server map_saver_cli -f $UGV_HOME/results/mapa_toolbox` (Toolbox) o
  `ros2 service call /slam/guardar_mapa std_srvs/srv/Trigger` (NDT, guarda un PCD).
- Los errores contra la pose real de Gazebo (`evaluar.py`) quedan en `$UGV_HOME/results` (CSV y resumen).
  K6 de la corrida más reciente: `ros2 run ugv_arandano evaluar_hallazgos.py`.

### Qué se verificó de esta copia

Se compiló con `colcon build` y se arrancó en modo sin interfaz (`gui:=false rviz:=false nav:=false yolo:=false`):
Gazebo cargó el mundo, apareció el modelo del vehículo, se listaron los tópicos de cámaras, `/imu` y `/odom`, y `/odom`
publicó mensajes. **No se verificó** en esa copia: la tasa de `/scan` y `/points`, Nav2, la misión completa, el
detector, la interfaz gráfica ni la reproducción de las cifras de `docs/`.

## Flujo de datos

| Bloque | Entrada | Salida |
|---|---|---|
| `libgazebo_ros_diff_drive` | `/cmd_vel` | `/odom` (encoders, 4 ruedas) |
| `ekf_node` | `/odom` (vx, vy), `/imu` (giro) | TF `odom → base_footprint` |
| `nube_a_scan` | `/points` (LiDAR 3D) | `/scan` |
| `slam_toolbox` o `ndt_slam` | `/scan` o `/points` | TF `map → odom`, mapa |
| Nav2 (Regulated Pure Pursuit) | `/scan`, TF | `/cmd_vel` |
| `evaluar.py` | `/ground_truth`, TF | métricas |
| `detector.py` | `/camara_izq` y `/camara_der` (imagen, profundidad), TF | `/deteccion/imagen`, `/deteccion/marcadores`, registros |

## Del CAD

De un ensamblaje CAD del equipo (el archivo fuente no se incluye) se tomaron las mallas de carrocería y de rueda
(`meshes/*.stl`), el diámetro de rueda de 121,5 mm, la batalla de 250 mm y la trocha de 310,5 mm entre centros de
rueda. `tools/f3z_a_stl.py` es la herramienta que extrajo las mallas (solo lectura del CAD); requiere el archivo
fuente, que no está en este repositorio.

## Supuestos de la simulación (no están en el CAD)

- Masas: chasis 5,5 kg, rueda 0,35 kg. Inercias de cajas y cilindros.
- LiDAR sobre el arco: 360°, −7° a 52°, 24 × 450 rayos, 10 Hz, ruido de 2 cm. Aproxima un Livox Mid-360; no
  reproduce su patrón de barrido.
- Dos cámaras RGB-D en el arco, una hacia cada lado; IMU en el centro.
- Mundo: 4 hileras de 14 m, plantas en maceta, pasillos con 2,2 m entre ejes de hilera, suelo plano y rígido.
- Arbustos: 6 variantes (cañas, ramitas, ~590 a 870 hojas con nervaduras, frutos) de hasta 0,8 m, generadas con
  `worlds/generar_plantas.py`. Las proporciones son supuestos, no medidas de campo.
- La clorosis son brotes amarillos con nervaduras verdes en posiciones conocidas; hay brotes verde claro como
  distractores.
- El LiDAR y la física ven cada planta como unas pocas esferas, no hoja por hoja.
- La fricción de las ruedas se eligió para la simulación; no representa arena.

## Limitaciones

- `ndt_slam` es solo front-end (escaneo contra submapa), sin cierre de bucle, en 2D (x, y, yaw), con PCL.
- El mapa empieza en la pose de aparición: mundo `(-1.0, -2.2)`.
- El detector se entrena con imágenes sintéticas: sus métricas no sirven como K1–K3 en campo.
- Un resultado en simulación no valida el desempeño en campo.
