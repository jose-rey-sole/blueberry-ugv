// SLAM con LiDAR 3D y registro NDT (front-end: escaneo contra submapa de keyframes).
// Prediccion con la odometria fusionada (encoders + IMU). Movimiento restringido a x, y, yaw.
// No incluye cierre de bucle.
#include <deque>
#include <filesystem>
#include <mutex>
#include <Eigen/Geometry>
#include <rclcpp/rclcpp.hpp>
#include <geometry_msgs/msg/pose_stamped.hpp>
#include <nav_msgs/msg/path.hpp>
#include <sensor_msgs/msg/point_cloud2.hpp>
#include <std_srvs/srv/trigger.hpp>
#include <tf2_eigen/tf2_eigen.hpp>
#include <tf2_ros/buffer.h>
#include <tf2_ros/transform_broadcaster.h>
#include <tf2_ros/transform_listener.h>
#include <pcl/filters/voxel_grid.h>
#include <pcl/io/pcd_io.h>
#include <pcl/registration/ndt.h>
#include <pcl/common/transforms.h>
#include <pcl_conversions/pcl_conversions.h>

using Punto = pcl::PointXYZ;
using Nube = pcl::PointCloud<Punto>;

static Eigen::Isometry3d planar(double x, double y, double yaw)
{
  Eigen::Isometry3d t = Eigen::Isometry3d::Identity();
  t.translation() << x, y, 0.0;
  t.linear() = Eigen::AngleAxisd(yaw, Eigen::Vector3d::UnitZ()).toRotationMatrix();
  return t;
}
static double yawDe(const Eigen::Isometry3d & t) {return std::atan2(t.linear()(1, 0), t.linear()(0, 0));}

class NdtSlam : public rclcpp::Node
{
public:
  NdtSlam() : Node("ndt_slam"), buffer_(get_clock()), listener_(buffer_), tf_(this)
  {
    res_ = declare_parameter("resolucion_ndt", 0.6);
    voxel_scan_ = declare_parameter("voxel_scan", 0.12);
    voxel_mapa_ = declare_parameter("voxel_mapa", 0.08);
    kf_dist_ = declare_parameter("keyframe_distancia", 0.35);
    kf_ang_ = declare_parameter("keyframe_angulo", 0.25);
    n_submapa_ = declare_parameter("keyframes_submapa", 40);
    ndt_.setResolution(res_);
    ndt_.setStepSize(0.1);
    ndt_.setTransformationEpsilon(0.005);
    ndt_.setMaximumIterations(30);
    pub_pose_ = create_publisher<geometry_msgs::msg::PoseStamped>("slam/pose", 10);
    pub_ruta_ = create_publisher<nav_msgs::msg::Path>("slam/ruta", 10);
    pub_mapa_ = create_publisher<sensor_msgs::msg::PointCloud2>("slam/mapa_nube", rclcpp::QoS(1).transient_local());
    sub_ = create_subscription<sensor_msgs::msg::PointCloud2>(
      "points", rclcpp::SensorDataQoS().keep_last(1),
      [this](sensor_msgs::msg::PointCloud2::ConstSharedPtr m) {cb(m);});
    srv_ = create_service<std_srvs::srv::Trigger>(
      "slam/guardar_mapa",
      [this](const std_srvs::srv::Trigger::Request::SharedPtr,
      std_srvs::srv::Trigger::Response::SharedPtr r) {
        const char * raiz = std::getenv("UGV_HOME");
        const std::filesystem::path dir = (raiz ? std::filesystem::path(raiz) :
          std::filesystem::path(std::getenv("HOME")) / "blueberry-ugv") / "results" / "maps";
        const std::string ruta = (dir / "mapa_ndt.pcd").string();
        auto m = mapaCompleto();
        std::error_code ec;
        std::filesystem::create_directories(dir, ec);
        r->success = !m->empty() && !ec && pcl::io::savePCDFileBinary(ruta, *m) == 0;
        r->message = ruta;
      });
    timer_ = create_wall_timer(std::chrono::seconds(2), [this]() {
          auto m = mapaCompleto();
          if (m->empty()) {return;}
          sensor_msgs::msg::PointCloud2 msg;
          pcl::toROSMsg(*m, msg);
          msg.header.frame_id = "map";
          msg.header.stamp = now();
          pub_mapa_->publish(msg);
        });
    ruta_.header.frame_id = "map";
  }

private:
  Nube::Ptr filtrar(const Nube::Ptr & in, double v)
  {
    Nube::Ptr out(new Nube);
    pcl::VoxelGrid<Punto> g;
    g.setLeafSize(v, v, v);
    g.setInputCloud(in);
    g.filter(*out);
    return out;
  }

  Nube::Ptr mapaCompleto()
  {
    Nube::Ptr m(new Nube);
    for (const auto & k : keyframes_) {*m += *k;}
    return m->empty() ? m : filtrar(m, voxel_mapa_);
  }

  void agregarKeyframe(const Nube::Ptr & base, const Eigen::Isometry3d & pose)
  {
    Nube::Ptr k(new Nube);
    pcl::transformPointCloud(*base, *k, pose.matrix().cast<float>());
    keyframes_.push_back(k);
    ultimo_kf_ = pose;
    Nube::Ptr sub(new Nube);
    const size_t ini = keyframes_.size() > static_cast<size_t>(n_submapa_) ? keyframes_.size() - n_submapa_ : 0;
    for (size_t i = ini; i < keyframes_.size(); ++i) {*sub += *keyframes_[i];}
    submapa_ = filtrar(sub, voxel_mapa_);
    ndt_.setInputTarget(submapa_);
  }

  void cb(const sensor_msgs::msg::PointCloud2::ConstSharedPtr & msg)
  {
    Eigen::Isometry3d odom_base, base_lidar;
    try {
      odom_base = tf2::transformToEigen(buffer_.lookupTransform(
            "odom", "base_footprint", msg->header.stamp, rclcpp::Duration::from_seconds(0.2)));
      base_lidar = tf2::transformToEigen(buffer_.lookupTransform(
            "base_footprint", msg->header.frame_id, tf2::TimePointZero));
    } catch (const tf2::TransformException & e) {
      RCLCPP_WARN_THROTTLE(get_logger(), *get_clock(), 2000, "Esperando TF: %s", e.what());
      return;
    }
    Nube cruda;
    pcl::fromROSMsg(*msg, cruda);
    Nube::Ptr base(new Nube);
    const Eigen::Affine3f t(base_lidar.matrix().cast<float>());
    for (const auto & p : cruda) {
      if (!std::isfinite(p.x) || !std::isfinite(p.y) || !std::isfinite(p.z)) {continue;}
      const float r = std::hypot(p.x, p.y);
      if (r < 0.35f || r > 18.0f) {continue;}
      Punto q;
      q.getVector3fMap() = t * p.getVector3fMap();
      if (q.z < 0.06f) {continue;}          // el suelo plano sesga el registro en x, y
      base->push_back(q);
    }
    if (base->size() < 100) {return;}

    if (keyframes_.empty()) {
      pose_ = odom_base;
      agregarKeyframe(base, pose_);
    } else {
      const Eigen::Isometry3d pred = pose_ * odom_ant_.inverse() * odom_base;
      Nube::Ptr fuente = filtrar(base, voxel_scan_);
      ndt_.setInputSource(fuente);
      Nube alineada;
      ndt_.align(alineada, pred.matrix().cast<float>());
      Eigen::Isometry3d est;
      est.matrix() = ndt_.getFinalTransformation().cast<double>();
      est = planar(est.translation().x(), est.translation().y(), yawDe(est));
      const Eigen::Isometry3d d = pred.inverse() * est;
      if (ndt_.hasConverged() && d.translation().norm() < 0.30 && std::abs(yawDe(d)) < 0.15) {
        pose_ = est;
      } else {
        pose_ = pred;
        RCLCPP_WARN_THROTTLE(get_logger(), *get_clock(), 2000, "Registro NDT rechazado, uso odometria");
      }
      const Eigen::Isometry3d m = ultimo_kf_.inverse() * pose_;
      if (m.translation().norm() > kf_dist_ || std::abs(yawDe(m)) > kf_ang_) {agregarKeyframe(base, pose_);}
    }
    odom_ant_ = odom_base;

    auto tf = tf2::eigenToTransform(pose_ * odom_base.inverse());
    tf.header.stamp = rclcpp::Time(msg->header.stamp) + rclcpp::Duration::from_seconds(0.15);
    tf.header.frame_id = "map";
    tf.child_frame_id = "odom";
    tf_.sendTransform(tf);
    geometry_msgs::msg::PoseStamped ps;
    ps.header.stamp = msg->header.stamp;
    ps.header.frame_id = "map";
    ps.pose = tf2::toMsg(pose_);
    pub_pose_->publish(ps);
    ruta_.header.stamp = ps.header.stamp;
    ruta_.poses.push_back(ps);
    if (ruta_.poses.size() % 5 == 0) {pub_ruta_->publish(ruta_);}
  }

  double res_, voxel_scan_, voxel_mapa_, kf_dist_, kf_ang_;
  int n_submapa_;
  pcl::NormalDistributionsTransform<Punto, Punto> ndt_;
  std::vector<Nube::Ptr> keyframes_;
  Nube::Ptr submapa_;
  Eigen::Isometry3d pose_, odom_ant_, ultimo_kf_;
  nav_msgs::msg::Path ruta_;
  tf2_ros::Buffer buffer_;
  tf2_ros::TransformListener listener_;
  tf2_ros::TransformBroadcaster tf_;
  rclcpp::Publisher<geometry_msgs::msg::PoseStamped>::SharedPtr pub_pose_;
  rclcpp::Publisher<nav_msgs::msg::Path>::SharedPtr pub_ruta_;
  rclcpp::Publisher<sensor_msgs::msg::PointCloud2>::SharedPtr pub_mapa_;
  rclcpp::Subscription<sensor_msgs::msg::PointCloud2>::SharedPtr sub_;
  rclcpp::Service<std_srvs::srv::Trigger>::SharedPtr srv_;
  rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<NdtSlam>());
  rclcpp::shutdown();
}
