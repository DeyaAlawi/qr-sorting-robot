import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String
from cv_bridge import CvBridge
import cv2
import numpy as np
from pyzbar import pyzbar

class QRDetector(Node):
    def __init__(self):
        super().__init__('qr_detector')
        self.bridge = CvBridge()
        self.subscription = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.image_callback,
            10)
        self.publisher_ = self.create_publisher(String, '/barcode', 10)

        # Cooldown tracking: stores the last time each QR data was published
        # A QR code will not be re-published until 15 seconds have passed
        # This prevents the camera spam from re-triggering a completed task
        self.last_published = {}
        self.cooldown_sec = 15.0

        self.get_logger().info('CRITICAL: Detector started. Looking for patterns...')

    def image_callback(self, msg):
        try:
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            
            gray = cv2.cvtColor(cv_image, cv2.COLOR_BGR2GRAY)
            alpha = 1.5
            beta = 0
            adjusted = cv2.convertScaleAbs(gray, alpha=alpha, beta=beta)
            
            results = pyzbar.decode(adjusted)
            if not results:
                results = pyzbar.decode(gray)

            if results:
                for qr in results:
                    data = qr.data.decode('utf-8')
                    now = self.get_clock().now().nanoseconds / 1e9

                    # Check cooldown — skip if this QR was published recently
                    last_time = self.last_published.get(data, 0.0)
                    if (now - last_time) < self.cooldown_sec:
                        continue  # still in cooldown, do not re-publish

                    # Cooldown passed — publish and record the time
                    self.get_logger().info(f'!!! PATTERN MATCHED: {data} !!!')
                    self.last_published[data] = now

                    out_msg = String()
                    out_msg.data = data
                    self.publisher_.publish(out_msg)

                    (x, y, w, h) = qr.rect
                    cv2.rectangle(cv_image, (x, y), (x + w, y + h), (0, 255, 0), 4)
            
            cv2.imshow("Robot Eye", cv_image)
            cv2.waitKey(1)
            
        except Exception as e:
            self.get_logger().error(f'SYSTEM CRASH IN DETECTOR: {str(e)}')

def main(args=None):
    rclpy.init(args=args)
    node = QRDetector()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    cv2.destroyAllWindows()
    node.destroy_node()
    rclpy.shutdown()