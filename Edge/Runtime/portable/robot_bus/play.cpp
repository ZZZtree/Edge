#include "portable_test/action/playback.hpp"
#include <rclcpp/rclcpp.hpp>
#include <rclcpp_action/rclcpp_action.hpp>
using namespace std::chrono_literals;
using A = portable_test::action::Playback;
namespace ac = rclcpp_action;
int main(int argc, char **argv) {
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("motion_replay");
  std::thread work;
  auto server = ac::create_server<A>(
      node, "portable_replay",
      [](auto, auto g) {
        return g->code == "PDALXH" || g->code == "PDBLXH"
                   ? ac::GoalResponse::ACCEPT_AND_EXECUTE
                   : ac::GoalResponse::REJECT;
      },
      [](auto) { return ac::CancelResponse::ACCEPT; },
      [&](auto h) {
        if (work.joinable())
          work.join();
        work = std::thread([h] {
          auto r = std::make_shared<A::Result>();
          int duration[] = {950, 620, 600, 600, 650, 210};
          for (char c : h->get_goal()->code) {
            auto f = std::make_shared<A::Feedback>();
            f->stage = std::string(1, c);
            h->publish_feedback(f);
            for (int i = 0; i < duration[r->completed]; i += 10) {
              if (h->is_canceling()) {
                h->canceled(r);
                return;
              }
              std::this_thread::sleep_for(10ms);
            }
            ++r->completed;
          }
          h->succeed(r);
        });
      });
  auto brain = std::make_shared<rclcpp::Node>("brain_replay");
  auto cli = ac::create_client<A>(brain, "portable_replay");
  rclcpp::executors::MultiThreadedExecutor ex(rclcpp::ExecutorOptions(), 3);
  ex.add_node(node);
  ex.add_node(brain);
  std::thread th([&] { ex.spin(); });
  if (!cli->wait_for_action_server(5s))
    abort();
  for (int i = 1; i < argc; i++) {
    A::Goal g;
    g.code = argv[i];
    ac::Client<A>::SendGoalOptions opts;
    opts.feedback_callback = [](auto, auto f) {
      std::cout << f->stage << std::flush;
    };
    auto h = cli->async_send_goal(g, opts).get();
    if (!h) {
      std::cout << " rejected " << g.code << std::endl;
      continue;
    }
    auto res = cli->async_get_result(h);
    if (i == argc - 1) {
      std::this_thread::sleep_for(1050ms);
      cli->async_cancel_goal(h).get();
    }
    auto r = res.get();
    std::cout << " completed " << r.result->completed << " canceled "
              << (r.code == ac::ResultCode::CANCELED) << std::endl;
  }
  if (work.joinable())
    work.join();
  ex.cancel();
  th.join();
  rclcpp::shutdown();
}
