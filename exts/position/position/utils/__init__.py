import omni.kit.app
ext_manager = omni.kit.app.get_app().get_extension_manager()
ext_manager.set_extension_enabled_immediate("omni.graph.action", True)
ext_manager.set_extension_enabled_immediate("omni.graph.window.action", True)

def initialize_ros1():
    """
    Initialize the ROS 1 environment.
    Returns True if ROS 1 modules are successfully imported, otherwise returns False.
    """
    try:
        import rospy
        from . import ros1_dict as ros_dict  # Import ROS 1 dictionary module
        from . import ros1_numpy as ros_numpy  # Import ROS 1 numpy module
        return True
    except ImportError as e:
        print(f"Failed to import ROS 1 modules: {e}")
        return False

def initialize_ros2():
    """
    Initialize the ROS 2 environment.
    Returns True if ROS 2 modules are successfully imported and rclpy is initialized, otherwise returns False.
    """
    try:
        import rclpy
        from . import ros2_dict as ros_dict  # Import ROS 2 dictionary module
        from . import ros2_numpy as ros_numpy  # Import ROS 2 numpy module
    except ImportError as e:
        print(f"Failed to import ROS 2 modules: {e}")
        return False

    # Initialize rclpy if ROS is not already initialized
    try:
        if not rclpy.ok():  # Check if rclpy is already initialized
            rclpy.init()  # Initialize ROS 2
    except Exception as e:
        print(f"Failed to initialize ROS 2: {e}")
        return False

    return True