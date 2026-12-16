// Copyright 2020 PAL Robotics S.L.
//
// Redistribution and use in source and binary forms, with or without
// modification, are permitted provided that the following conditions are met:
//
//    * Redistributions of source code must retain the above copyright
//      notice, this list of conditions and the following disclaimer.
//
//    * Redistributions in binary form must reproduce the above copyright
//      notice, this list of conditions and the following disclaimer in the
//      documentation and/or other materials provided with the distribution.
//
//    * Neither the name of the PAL Robotics S.L. nor the names of its
//      contributors may be used to endorse or promote products derived from
//      this software without specific prior written permission.
//
// THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
// AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
// IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
// ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE
// LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
// CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
// SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
// INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
// CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
// ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
// POSSIBILITY OF SUCH DAMAGE.

/*
 * @author Enrique Fernandez
 * @author Siegfried Gevatter
 * @author Jeremie Deray
 * @author Hongrui Zheng
 */

#ifndef ACKERMANN_MUX__ACKERMANN_MUX_HPP_
#define ACKERMANN_MUX__ACKERMANN_MUX_HPP_

#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/bool.hpp>
#include <std_msgs/msg/header.hpp>
#include <ackermann_msgs/msg/ackermann_drive_stamped.hpp>

#include <list>
#include <memory>
#include <string>

using std::chrono_literals::operator""s;

namespace ackermann_mux
{
// Forwarding declarations:
class AckermannMuxDiagnostics;
struct AckermannMuxDiagnosticsStatus;
class VelocityTopicHandle;
class LockTopicHandle;

/**
 * @brief The AckermannMux class implements a top-level ackermann multiplexer module
 * that priorize different velocity command topic inputs according to locks.
 */
class AckermannMux : public rclcpp::Node
{
public:
  template<typename T>
  using handle_container = std::list<T>;

  using velocity_topic_container = handle_container<VelocityTopicHandle>;
  using lock_topic_container = handle_container<LockTopicHandle>;

  explicit AckermannMux();
  ~AckermannMux() = default;

  void init();

  bool hasPriority(const VelocityTopicHandle & ackermann);

  void publishAckermann(const ackermann_msgs::msg::AckermannDriveStamped::ConstSharedPtr & msg);

  void updateDiagnostics();

protected:
  typedef AckermannMuxDiagnostics diagnostics_type;
  typedef AckermannMuxDiagnosticsStatus status_type;

  rclcpp::TimerBase::SharedPtr diagnostics_timer_;

  static constexpr std::chrono::duration<int64_t> DIAGNOSTICS_PERIOD = 1s;

  /**
   * @brief velocity_hs_ Velocity topics' handles.
   * Note that if we use a vector, as a consequence of the re-allocation and
   * the fact that we have a subscriber inside with a pointer to 'this', we
   * must reserve the number of handles initially.
   */
  std::shared_ptr<velocity_topic_container> velocity_hs_;
  std::shared_ptr<lock_topic_container> lock_hs_;

  rclcpp::Publisher<ackermann_msgs::msg::AckermannDriveStamped>::SharedPtr cmd_pub_;

  ackermann_msgs::msg::AckermannDriveStamped last_cmd_;

  template<typename T>
  void getTopicHandles(const std::string & param_name, handle_container<T> & topic_hs);

  int getLockPriority();

  std::shared_ptr<diagnostics_type> diagnostics_;
  std::shared_ptr<status_type> status_;

  // (12/17 fast release) explicit teleop release: a message on release_topic (sent by agent_node after the keyboard's
  // `r`, only with its fast_release parameter) masks every input with priority >= release_min_priority at once (see
  // VelocityTopicHandle::release); an acknowledgement goes out on release_ack_topic. release_topic '' = off.
  rclcpp::Subscription<std_msgs::msg::Header>::SharedPtr release_sub_;
  rclcpp::Publisher<std_msgs::msg::Header>::SharedPtr release_ack_pub_;
  int release_min_priority_{100};
  double release_grace_{0.05};
  void releaseCallback(const std_msgs::msg::Header::ConstSharedPtr msg);
  // (12/17 Codex r191 #3) handoff release: drive_watchdog publishes a Header (frame_id = the input's topic or its key in
  // `topics`, e.g. 'watchdog') on handoff_release_topic when it goes silent -> that input counts as expired at once instead of masking
  // navigation for its timeout. Only inputs with priority < release_min_priority (never teleop). '' = off.
  rclcpp::Subscription<std_msgs::msg::Header>::SharedPtr handoff_sub_;
  double handoff_grace_{0.01};
  void handoffCallback(const std_msgs::msg::Header::ConstSharedPtr msg);
};

}  // namespace ackermann_mux

#endif  // ACKERMANN_MUX__ACKERMANN_MUX_HPP_
