"""Gazebo Classic + UGV + EKF + SLAM (toolbox | ndt) + Nav2 + RViz."""
import os
import xacro
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription, OpaqueFunction,
                            SetEnvironmentVariable, TimerAction)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def montar(context):
    arg = lambda n: LaunchConfiguration(n).perform(context)
    si = lambda n: arg(n).lower() == 'true'
    pkg = get_package_share_directory('ugv_arandano')
    gz = get_package_share_directory('gazebo_ros')
    sim = {'use_sim_time': True}
    slam = arg('slam')
    if slam not in ('toolbox', 'ndt'):
        raise RuntimeError('slam debe ser toolbox o ndt')
    urdf = xacro.process_file(os.path.join(pkg, 'urdf', 'ugv.urdf.xacro'),
                              mappings={'trocha_efectiva': arg('trocha_efectiva')}).toxml()
    # sin comentarios: algunos plugins no aceptan el URDF con ellos
    import re
    urdf = re.sub(r'<!--.*?-->', '', urdf, flags=re.S)

    def incluir(ruta, **a):
        return IncludeLaunchDescription(PythonLaunchDescriptionSource(ruta),
                                        launch_arguments=a.items())

    acciones = [
        incluir(os.path.join(gz, 'launch', 'gzserver.launch.py'),
                world=os.path.join(pkg, 'worlds', 'arandanos.world')),
        Node(package='robot_state_publisher', executable='robot_state_publisher',
             parameters=[sim, {'robot_description': urdf}]),
        Node(package='gazebo_ros', executable='spawn_entity.py', output='screen',
             arguments=['-topic', 'robot_description', '-entity', 'ugv', '-x', '-1.0', '-y', '-2.2', '-z', '0.02',
                        '-timeout', '120']),
        Node(package='robot_localization', executable='ekf_node', name='ekf_filter_node',
             parameters=[os.path.join(pkg, 'config', 'ekf.yaml')]),
        Node(package='ugv_arandano', executable='nube_a_scan', parameters=[sim]),
    ]
    if si('gui'):
        acciones.append(incluir(os.path.join(gz, 'launch', 'gzclient.launch.py')))
        # la camara de Gazebo sigue al robot (clic derecho en la escena para soltarla)
        acciones.append(TimerAction(period=14.0, actions=[ExecuteProcess(
            cmd=['gz', 'camera', '-c', 'gzclient_camera', '-f', 'ugv'])]))
    if slam == 'toolbox':
        acciones.append(Node(package='slam_toolbox', executable='async_slam_toolbox_node', name='slam_toolbox',
                             output='screen', parameters=[os.path.join(pkg, 'config', 'slam_toolbox.yaml')]))
    else:
        acciones.append(Node(package='ugv_arandano', executable='ndt_slam', output='screen', parameters=[sim]))
    if si('nav'):
        nav = os.path.join(get_package_share_directory('nav2_bringup'), 'launch', 'navigation_launch.py')
        acciones.append(TimerAction(period=8.0, actions=[incluir(
            nav, use_sim_time='true', params_file=os.path.join(pkg, 'config', 'nav2.yaml'), autostart='true')]))
    if si('gui') and si('ordenar'):
        acciones.append(Node(package='ugv_arandano', executable='ordenar_ventanas.py', output='screen'))
    if si('rviz'):
        acciones.append(Node(package='rviz2', executable='rviz2', parameters=[sim],
                             arguments=['-d', os.path.join(pkg, 'rviz', 'ugv.rviz')]))
    if si('evaluar'):
        acciones.append(Node(package='ugv_arandano', executable='evaluar.py', output='screen',
                             parameters=[sim, {'etiqueta': slam}]))
    if si('yolo'):
        casa = os.environ.get('UGV_HOME', os.path.expanduser('~/blueberry-ugv'))
        python = casa + '/vision/venv_yolo/bin/python'
        modelo = casa + '/vision/modelo/clorosis.pt'
        if not (os.path.exists(python) and os.path.exists(modelo)):
            raise RuntimeError('Falta el entorno o el modelo YOLO; ejecute: bash $UGV_HOME/vision/entrenar.sh (o use yolo:=false)')
        acciones.append(ExecuteProcess(
            cmd=[python, os.path.join(get_package_share_directory('ugv_arandano'), '..', '..', 'lib',
                                      'ugv_arandano', 'detector.py'),
                 '--ros-args', '-p', 'use_sim_time:=true', '-p', f'etiqueta:={slam}', '-p', f'ventana:={arg("gui").lower()}'],
            additional_env={'PYTHONNOUSERSITE': '1', 'YOLO_CONFIG_DIR': casa + '/vision/config', 'MPLBACKEND': 'Agg'},
            output='screen'))
    if si('mision'):
        acciones.append(TimerAction(period=20.0, actions=[Node(
            package='ugv_arandano', executable='mision.py', output='screen', parameters=[sim])]))
    return acciones


def generate_launch_description():
    pkg_share = os.path.dirname(get_package_share_directory('ugv_arandano'))
    return LaunchDescription([
        DeclareLaunchArgument('slam', default_value='toolbox', description='toolbox | ndt'),
        DeclareLaunchArgument('nav', default_value='true'),
        DeclareLaunchArgument('gui', default_value='true'),
        DeclareLaunchArgument('rviz', default_value='true'),
        DeclareLaunchArgument('mision', default_value='false'),
        DeclareLaunchArgument('evaluar', default_value='true'),
        DeclareLaunchArgument('yolo', default_value='true'),
        DeclareLaunchArgument('ordenar', default_value='true'),
        DeclareLaunchArgument('trocha_efectiva', default_value='0.47'),
        SetEnvironmentVariable('GAZEBO_MODEL_DATABASE_URI', ''),
        SetEnvironmentVariable('GAZEBO_MODEL_PATH', pkg_share + ':/usr/share/gazebo-11/models:' +
                               os.environ.get('GAZEBO_MODEL_PATH', '')),
        OpaqueFunction(function=montar),
    ])
