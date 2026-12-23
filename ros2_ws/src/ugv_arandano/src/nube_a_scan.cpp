// Proyecta la nube 3D a un LaserScan 2D (para SLAM Toolbox y los costmaps de Nav2).
#include <cmath>
#include <limits>
#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/laser_scan.hpp>
#include <sensor_msgs/msg/point_cloud2.hpp>
#include <sensor_msgs/point_cloud2_iterator.hpp>

class NubeAScan : public rclcpp::Node
{
public:
  NubeAScan() : Node("nube_a_scan")
  {
    altura_ = declare_parameter("altura_lidar", 0.330);   // sobre el suelo [m]
    zmin_ = declare_parameter("z_min", 0.08);
    zmax_ = declare_parameter("z_max", 0.70);
    pub_ = create_publisher<sensor_msgs::msg::LaserScan>("scan", rclcpp::SensorDataQoS().reliable());
    sub_ = create_subscription<sensor_msgs::msg::PointCloud2>(
      "points", rclcpp::SensorDataQoS(),
      [this](sensor_msgs::msg::PointCloud2::ConstSharedPtr n) {cb(*n);});
  }

private:
  void cb(const sensor_msgs::msg::PointCloud2 & n)
  {
    constexpr int N = 450;
    sensor_msgs::msg::LaserScan s;
    s.header = n.header;
    s.angle_min = -M_PI;
    s.angle_increment = 2 * M_PI / N;
    s.angle_max = M_PI - s.angle_increment;
    s.range_min = 0.30;
    s.range_max = 25.0;
    s.scan_time = 0.1;
    s.ranges.assign(N, std::numeric_limits<float>::infinity());
    sensor_msgs::PointCloud2ConstIterator<float> x(n, "x"), y(n, "y"), z(n, "z");
    for (; x != x.end(); ++x, ++y, ++z) {
      const double h = *z + altura_;
      const double r = std::hypot(*x, *y);
      if (!std::isfinite(r) || h < zmin_ || h > zmax_ || r < s.range_min || r > s.range_max) {continue;}
      const int i = std::min(N - 1, std::max(0, static_cast<int>((std::atan2(*y, *x) + M_PI) / s.angle_increment)));
      s.ranges[i] = std::min(s.ranges[i], static_cast<float>(r));
    }
    pub_->publish(s);
  }
  double altura_, zmin_, zmax_;
  rclcpp::Publisher<sensor_msgs::msg::LaserScan>::SharedPtr pub_;
  rclcpp::Subscription<sensor_msgs::msg::PointCloud2>::SharedPtr sub_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<NubeAScan>());
  rclcpp::shutdown();
}
