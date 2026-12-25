#include <fstream>
#include <rclcpp/rclcpp.hpp>
#include <rclcpp_lifecycle/lifecycle_node.hpp>
#include <std_msgs/msg/u_int8_multi_array.hpp>
#include <std_srvs/srv/trigger.hpp>
using namespace std::chrono_literals;
using Msg = std_msgs::msg::UInt8MultiArray;
using S = std_srvs::srv::Trigger;
long us() {
  return std::chrono::duration_cast<std::chrono::microseconds>(
             std::chrono::steady_clock::now().time_since_epoch())
      .count();
}
int main(int argc, char **argv) {
  rclcpp::init(argc, argv);
  int mode = atoi(argv[1]);
  auto src = std::make_shared<rclcpp_lifecycle::LifecycleNode>("sim_camera");
  auto sink = std::make_shared<rclcpp::Node>("motion_monitor");
  auto q = rclcpp::QoS(mode ? 1 : 20)
               .deadline(100ms)
               .liveliness(RMW_QOS_POLICY_LIVELINESS_AUTOMATIC);
  if (mode == 2)
    q.best_effort().lifespan(50ms);
  auto pub = src->create_publisher<Msg>("sim_rgbd", q);
  src->configure();
  src->activate();
  pub->on_activate();
  auto cg =
      sink->create_callback_group(rclcpp::CallbackGroupType::MutuallyExclusive);
  rclcpp::SubscriptionOptions opt;
  opt.callback_group = cg;
  std::vector<long> age;
  std::atomic<long> last{0};
  std::atomic<int> trips{0}, recovered{0};
  bool stalled = false;
  auto sub = sink->create_subscription<Msg>(
      "sim_rgbd", q,
      [&](Msg::ConstSharedPtr msg) {
        long t;
        memcpy(&t, msg->data.data(), 8);
        age.push_back(us() - t);
        last = t;
        std::this_thread::sleep_for(17ms);
      },
      opt);
  auto watch = sink->create_wall_timer(5ms, [&]() {
    if (!last)
      return;
    bool bad = us() - last > 80000;
    if (bad && !stalled)
      trips++;
    if (!bad && stalled)
      recovered++;
    stalled = bad;
  });
  auto srv =
      sink->create_service<S>("check_sim", [&](std::shared_ptr<S::Request>,
                                               std::shared_ptr<S::Response> r) {
        r->success = !stalled;
      });
  auto cli = src->create_client<S>("check_sim");
  rclcpp::executors::MultiThreadedExecutor ex(rclcpp::ExecutorOptions(), 3);
  ex.add_node(src->get_node_base_interface());
  ex.add_node(sink);
  std::thread th([&] { ex.spin(); });
  Msg frames[3];
  for (int j = 0; j < 3; j++) {
    auto &d = frames[j].data;
    d.resize(840016);
    if (!std::ifstream("cam" + std::to_string(j) + ".bin", std::ios::binary)
             .read((char *)d.data() + 16, 840000))
      abort();
  }
  while (!pub->get_subscription_count())
    std::this_thread::sleep_for(10ms);
  auto check = [&]() {
    auto f = cli->async_send_request(std::make_shared<S::Request>());
    return f.get()->success;
  };
  auto t0 = us();
  bool fault = false, ok = false;
  for (long i = 0; i < 180; i++) {
    if (i == 90) {
      std::this_thread::sleep_for(150ms);
      fault = !check();
      t0 = us() - i * 11111;
    }
    std::this_thread::sleep_for(
        std::chrono::microseconds(std::max(0L, t0 + i * 11111 - us())));
    auto &m = frames[i % 3];
    long t = us();
    memcpy(m.data.data(), &t, 8);
    memcpy(m.data.data() + 8, &i, 8);
    pub->publish(m);
    if (i == 110)
      ok = check();
  }
  watch->cancel();
  std::this_thread::sleep_for(450ms);
  ex.cancel();
  th.join();
  pub->on_deactivate();
  src->deactivate();
  src->cleanup();
  std::sort(age.begin(), age.end());
  std::cout << mode << " received " << age.size() << " p99_us "
            << age.at(age.size() * 99 / 100) << " under50ms "
            << std::count_if(age.begin(), age.end(),
                             [](long x) { return x <= 50000; })
            << " fault " << fault << " recovered " << ok << " trips " << trips
            << " recoveries " << recovered << std::endl;
  rclcpp::shutdown();
}
