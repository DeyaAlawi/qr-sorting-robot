import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint
from rclpy.executors import MultiThreadedExecutor
from rclpy.callback_groups import ReentrantCallbackGroup
from linkattacher_msgs.srv import AttachLink, DetachLink
import time

class QRCoordinator(Node):
    def __init__(self):
        super().__init__('qr_coordinator')
        
        self.callback_group = ReentrantCallbackGroup()

        # Joint trajectory publisher
        self.joint_pub = self.create_publisher(
            JointTrajectory,
            '/arm_controller/joint_trajectory',
            10
        )

        # LinkAttacher service clients
        self.attach_client = self.create_client(
            AttachLink,
            '/ATTACHLINK',
            callback_group=self.callback_group
        )
        self.detach_client = self.create_client(
            DetachLink,
            '/DETACHLINK',
            callback_group=self.callback_group
        )

        # QR code subscriber
        self.subscription = self.create_subscription(
            String,
            '/barcode',
            self.qr_callback,
            10,
            callback_group=self.callback_group
        )

        self.joint_names = [
            'shoulder_joint',
            'waist_joint',
            'elbow_joint',
            'wrist_pitch_joint',
            'wrist_roll_joint'
        ]

        self.poses = {
            "Scan_pose":   [0.630,  0.0,  1.642, -0.230, 0.0],
            "Pickup_pose": [0.836,  0.0,  1.344,  0.962, 0.0],
            "Bin_A":       [0.836, -1.0,  1.344,  0.962, 0.0],
            "Bin_B":       [0.836,  1.0,  1.344,  0.962, 0.0]
        }

        # Robot info
        self.robot_model_name = 'my_robot'
        self.robot_link_name  = 'hand_link'

        # Cube model and link names from world file
        self.cube_info = {
            "Bin_A": ("cube_bin_1", "link_bin_1"),
            "Bin_B": ("cube_bin_2", "link_bin_2")
        }

        self.busy = False
        self.get_logger().info('Coordinator Initialized. Moving to Scan Pose...')

        self.timer = self.create_timer(
            2.0,
            self.initial_setup,
            callback_group=self.callback_group
        )

    # ---------------------------------------------------------------------------
    # STARTUP
    # ---------------------------------------------------------------------------

    def initial_setup(self):
        self.timer.cancel()
        self.send_joint_goal("Scan_pose")
        self.get_logger().info('Robot in SCANNING POSE. Waiting for QR code...')

    # ---------------------------------------------------------------------------
    # QR CALLBACK
    # ---------------------------------------------------------------------------

    def qr_callback(self, msg):
        if self.busy:
            return

        self.busy = True
        qr_data = msg.data.lower()
        self.get_logger().info(f'>>> QR DETECTED: "{qr_data}"')

        target = "Bin_A" if ("1" in qr_data or "a" in qr_data) else "Bin_B"

        try:
            self.execute_full_task(target)
        finally:
            self.busy = False
            self.get_logger().info('READY: Coordinator is free, waiting for next QR...')

    # ---------------------------------------------------------------------------
    # MAIN TASK SEQUENCE
    # ---------------------------------------------------------------------------

    def execute_full_task(self, target):
        cube_model, cube_link = self.cube_info[target]

        # 1. Move to pickup position
        self.get_logger().info('Moving to Pickup position...')
        self.send_joint_goal("Pickup_pose")
        time.sleep(3.0)

        # 2. Attach
        self.get_logger().info(f'ATTACHING: Grabbing [{cube_model}]...')
        self.call_service(self.attach_client, cube_model, cube_link, attach=True)
        time.sleep(1.0)

        # 3. Deliver
        self.get_logger().info(f'Moving to {target}...')
        self.send_joint_goal(target)
        time.sleep(4.5)

        # 4. Detach
        self.get_logger().info(f'DETACHING: Dropping [{cube_model}] in {target}...')
        self.call_service(self.detach_client, cube_model, cube_link, attach=False)
        time.sleep(1.0)

        # 5. Return to scan pose
        self.get_logger().info('Task complete. Returning to Scan Pose.')
        self.send_joint_goal("Scan_pose")

    # ---------------------------------------------------------------------------
    # GRIPPER HELPER — safe version, no spin_until_future_complete
    # ---------------------------------------------------------------------------

    def call_service(self, client, cube_model, cube_link, attach: bool):
        # Wait for service to be available
        if not client.wait_for_service(timeout_sec=3.0):
            action = 'ATTACH' if attach else 'DETACH'
            self.get_logger().error(f'{action} service unavailable!')
            return

        # Build request (AttachLink and DetachLink have identical fields)
        if attach:
            req = AttachLink.Request()
        else:
            req = DetachLink.Request()

        req.model1_name = self.robot_model_name
        req.link1_name  = self.robot_link_name
        req.model2_name = cube_model
        req.link2_name  = cube_link

        # Send async and wait manually with a timeout — safe inside MultiThreadedExecutor
        future = client.call_async(req)
        timeout = 5.0
        start = time.time()
        while not future.done():
            time.sleep(0.05)
            if time.time() - start > timeout:
                self.get_logger().error('Service call timed out!')
                return

        if future.result() is not None:
            action = 'Attach' if attach else 'Detach'
            self.get_logger().info(f'{action} SUCCESS.')
        else:
            action = 'Attach' if attach else 'Detach'
            self.get_logger().error(f'{action} FAILED.')

    # ---------------------------------------------------------------------------
    # JOINT MOVEMENT
    # ---------------------------------------------------------------------------

    def send_joint_goal(self, pose_name):
        msg = JointTrajectory()
        msg.joint_names = self.joint_names
        point = JointTrajectoryPoint()
        point.positions = self.poses[pose_name]
        point.time_from_start.sec = 2
        msg.points = [point]
        self.joint_pub.publish(msg)


# -------------------------------------------------------------------------------
# ENTRY POINT
# -------------------------------------------------------------------------------

def main(args=None):
    rclpy.init(args=args)
    node = QRCoordinator()
    executor = MultiThreadedExecutor()
    executor.add_node(node)
    try:
        executor.spin()
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()
