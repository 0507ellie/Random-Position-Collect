import time
import queue
import usdrt.Sdf
import omni.kit
import omni.graph.core as og
import numpy as np
import omni.kit.app
from typing import *
from pathlib import Path
from abc import abstractmethod

try:
    import rclpy
    from rclpy.node import Node
except ImportError:
    print("rclpy not found. Attempting to install...")
    omni.kit.pipapi.install("rclpy")
    try:
        import rclpy
        from rclpy.node import Node

    except ImportError:
        print("rclpy not found. Don't install...") 

from .utils import initialize_ros2
ROS_SUCCESS = initialize_ros2()
ROS_GRAPH = None
ISAACSIM_VERSION = omni.kit.app.get_app().get_app_version()

#TODO: 每個camera都個別定義三個topic
RGB_TOPIC = "/InferEngine/RosStream/rgb"
DETECT_TOPIC = "/InferEngine/RosStream/detect"
SEGMENT_TOPIC = "/InferEngine/RosStream/segment"

if ROS_SUCCESS :
    from std_msgs.msg import Header
    from sensor_msgs.msg import Image, CompressedImage, CameraInfo
    from vision_msgs.msg import Detection2DArray,  Detection2D, ObjectHypothesisWithPose, Detection3DArray
    from std_msgs.msg import String
    from .utils import ros_image
        
    class MiddleSubscriber(Node):
        def __init__(self):
            super().__init__('image_subscriber')

            self.create_subscription(
                Image, "/Isaac" + RGB_TOPIC, self._callback_rgb_subscriber, 10)
            self._rgb_queue = queue.Queue(maxsize=5)

            self.rgb_image_pub = self.create_publisher(
                CompressedImage, RGB_TOPIC, 10)

            self.create_subscription(
                Image, "/Isaac" + SEGMENT_TOPIC, self._callback_segment_subscriber, 10)
            self._segment_queue = queue.Queue(maxsize=5)

            self.segment_image_pub = self.create_publisher(
                CompressedImage, SEGMENT_TOPIC, 10)

        def _callback_rgb_subscriber(self, data: Union[Image, CompressedImage]):
            if self._rgb_queue.full():
                self._rgb_queue.get(timeout=0.001)
            self._rgb_queue.put(data, timeout=0.001)

        def get_rgb_results(self):
            if not self.has_rgb():
                return None, None
            data = self._rgb_queue.get(timeout=0.05)

            return data.header, ros_image.imgify(data, "bgr8")
        
        def has_rgb(self):
            return self._rgb_queue.qsize() > 0

        def _callback_segment_subscriber(self, data: Union[Image, CompressedImage]):
            if self._segment_queue.full():
                self._segment_queue.get(timeout=0.001)
            self._segment_queue.put(data, timeout=0.001)

        def get_segment_results(self):
            if not self.has_segment():
                return None, None
            data = self._segment_queue.get(timeout=0.05)

            return data.header, ros_image.imgify(data)
        
        def has_segment(self):
            return self._segment_queue.qsize() > 0
    
def run_ros_backend(timeline, window):
    print("[ROS Backend] Initializing ROS backend loop...")
    if ROS_SUCCESS :
        subscriber = MiddleSubscriber()
        
        # Simulate physics
        while rclpy.ok():
            if not window._controller:
                break 

            if not timeline.is_playing():
                time.sleep(1)
                continue

            rclpy.spin_once(subscriber, timeout_sec=0.1)

            if subscriber.has_rgb():
                color_header, color_image = subscriber.get_rgb_results()
                
                # Copy the header from the incoming message to the outgoing message
                image_msg = ros_image.msgify(subscriber.rgb_image_pub.msg_type, color_image, quality=60)
                image_msg.header = color_header 
                subscriber.rgb_image_pub.publish(image_msg)

            if subscriber.has_segment():
                semantic_header, semantic_image = subscriber.get_segment_results()
                
                # Copy the header from the incoming message to the outgoing message
                image_msg = ros_image.msgify(subscriber.segment_image_pub.msg_type, semantic_image.astype(np.uint16), quality=100)
                image_msg.header = semantic_header
                subscriber.segment_image_pub.publish(image_msg)
        
        print("[ROS Backend] Shutting down ROS backend.")
        subscriber.destroy_node()
        rclpy.shutdown()
    else:
        print("[ROS Backend] System not support ROS. Skipping ...")

# def create_ros_action_graph(camera_prim_path: str):
#     global ROS_SUCCESS, ROS_GRAPH, ISAACSIM_VERSION

#     if ROS_SUCCESS and ROS_GRAPH is None:
#         if ISAACSIM_VERSION == "4.5.0":
#             print("collect !")
#             ros_nodes = [
#                 ("IsaacSimulationGate", "isaacsim.core.nodes.IsaacSimulationGate"),
#                 ("IsaacRunOneSimulationFrame", "isaacsim.core.nodes.OgnIsaacRunOneSimulationFrame"),
#                 ("Context", "isaacsim.ros2.bridge.ROS2Context"),
#                 # single camera
#                 ("CreateRenderProduct", "isaacsim.core.nodes.IsaacCreateRenderProduct"),
#                 ("PublishRGBImage", "isaacsim.ros2.bridge.ROS2CameraHelper"),
#                 ("PublishDetectInfo", "isaacsim.ros2.bridge.ROS2CameraHelper"),
#                 ("PublishSegmentnfo", "isaacsim.ros2.bridge.ROS2CameraHelper"),
#             ]
#         else:
#             ros_nodes = [
#                 ("IsaacSimulationGate", "omni.isaac.core_nodes.IsaacSimulationGate"),
#                 ("IsaacRunOneSimulationFrame", "omni.isaac.core_nodes.OgnIsaacRunOneSimulationFrame"),
#                 ("Context", "omni.isaac.ros2_bridge.ROS2Context"),
#                 # single camera
#                 ("CreateRenderProduct", "omni.isaac.core_nodes.IsaacCreateRenderProduct"),
#                 ("PublishRGBImage", "omni.isaac.ros2_bridge.ROS2CameraHelper"),
#                 ("PublishDetectInfo", "omni.isaac.ros2_bridge.ROS2CameraHelper"),
#                 ("PublishSegmentnfo", "omni.isaac.ros2_bridge.ROS2CameraHelper"),
#             ]
#         try:       
#             (ROS_GRAPH, nodes, prims, name_to_object_map) =  og.Controller.edit(
#                 {"graph_path": "/Replicator/ActionGraph/ROSGraph", "evaluator_name": "execution"},
#                 {
#                     og.Controller.Keys.CREATE_NODES: [
#                         ("OnPlaybackTick", "omni.graph.action.OnPlaybackTick"),
#                         *ros_nodes
#                     ],
#                     og.Controller.Keys.CONNECT: [
#                             # Need
#                             ("OnPlaybackTick.outputs:tick",  "IsaacSimulationGate.inputs:execIn"),
#                             ("IsaacSimulationGate.outputs:execOut", "IsaacRunOneSimulationFrame.inputs:execIn"), 
#                             ("IsaacRunOneSimulationFrame.outputs:step", "CreateRenderProduct.inputs:execIn"),
#                             # single camera
#                             ("Context.outputs:context", "PublishRGBImage.inputs:context"),
#                             ("CreateRenderProduct.outputs:execOut", "PublishRGBImage.inputs:execIn"),
#                             ("CreateRenderProduct.outputs:renderProductPath", "PublishRGBImage.inputs:renderProductPath"),
#                             ("Context.outputs:context", "PublishDetectInfo.inputs:context"),
#                             ("CreateRenderProduct.outputs:execOut", "PublishDetectInfo.inputs:execIn"),
#                             ("CreateRenderProduct.outputs:renderProductPath", "PublishDetectInfo.inputs:renderProductPath"),
#                             ("Context.outputs:context", "PublishSegmentnfo.inputs:context"),
#                             ("CreateRenderProduct.outputs:execOut", "PublishSegmentnfo.inputs:execIn"),
#                             ("CreateRenderProduct.outputs:renderProductPath", "PublishSegmentnfo.inputs:renderProductPath"),
#                     ],
#                     og.Controller.Keys.SET_VALUES: [
#                         ("IsaacSimulationGate.inputs:step", 4),
#                         # single camera
#                         ("CreateRenderProduct.inputs:cameraPrim", usdrt.Sdf.Path(camera_prim_path)),
#                         ("PublishRGBImage.inputs:topicName", "/Isaac" + RGB_TOPIC),
#                         ("PublishDetectInfo.inputs:enableSemanticLabels", True),
#                         ("PublishDetectInfo.inputs:semanticLabelsTopicName", DETECT_TOPIC  + "/class_name"),
#                         ("PublishDetectInfo.inputs:type", "bbox_2d_tight"),
#                         ("PublishDetectInfo.inputs:topicName", DETECT_TOPIC),
                        
#                         ("PublishSegmentnfo.inputs:enableSemanticLabels", True),
#                         ("PublishSegmentnfo.inputs:semanticLabelsTopicName", SEGMENT_TOPIC  + "/class_name"),
#                         ("PublishSegmentnfo.inputs:type", "semantic_segmentation"),
#                         ("PublishSegmentnfo.inputs:topicName", "/Isaac" + SEGMENT_TOPIC),
#                     ],
#                 },
#             )
#             print("[ROS Graph] Initializing ROS Graph Success ...")
#         except Exception as e:
#             print(e)
#         pass


class Node:
    def __init__(self, name, node_type):
        self.name = name
        self.node_type = node_type
        self.attributes = []
        self.values = []
        self.connections = []

    def add_attribute(self, attribute_name, attribute_type):
        self.attributes.append((f"{self.name}.{attribute_name}", attribute_type))
        return self

    def set_value(self, attribute_name, attribute_value):
        self.values.append((f"{self.name}.{attribute_name}", attribute_value))
        return self

    def add_connection(self, attribute_name, target):
        self.connections.append((f"{self.name}.{attribute_name}", target))
        return self

    def to_dict(self):
        return {
            "name": self.name,
            "type": self.node_type,
            "attributes": self.attributes,
            "values": self.values,
            "connections": self.connections
        }

class NodeFactory:
    def __init__(self):
        self.nodes = {}

    def create_node(self, name, node_class) -> Node:
        if name not in self.nodes:
            self.nodes[name] = Node(name, node_class)
        return self.nodes[name]

    def get_all_nodes(self) -> list:
        return list(self.nodes.values())

class VariableFactory:
    def __init__(self):
        self.variables = {}
        self.default_values = {}

    def create_variable(self, name, var_type, default_value=None):
        if name not in self.variables:
            self.variables[name] = (name, var_type)
            self.default_values[name] = default_value
        return self

    def get_all_variables(self):
        return list(self.variables.values())

class ImageActionGraph:
    def __init__(self, camera_prim_path: str):
        self._keys = og.Controller.Keys
        self._node_factory = NodeFactory()
        self._variable_factory = VariableFactory()
        self.camera_prim_path = camera_prim_path

    def get_graph_path(self) -> str:
        return "/Replicator/ActionGraph/ROSGraph"

    def setup(self):
        
        if ISAACSIM_VERSION == "4.5.0":
            ros_nodes = {
                "IsaacSimulationGate" : "isaacsim.core.nodes.IsaacSimulationGate",
                "IsaacRunOneSimulationFrame" : "isaacsim.core.nodes.OgnIsaacRunOneSimulationFrame",
                "Context" : "isaacsim.ros2.bridge.ROS2Context",
                # single camera
                "CreateRenderProduct" : "isaacsim.core.nodes.IsaacCreateRenderProduct",
                "PublishRGBImage" : "isaacsim.ros2.bridge.ROS2CameraHelper",
                "PublishDetectInfo" : "isaacsim.ros2.bridge.ROS2CameraHelper",
                "PublishSegmentnfo" :  "isaacsim.ros2.bridge.ROS2CameraHelper",
            }
        else:
            ros_nodes = {
                "IsaacSimulationGate" : "omni.isaac.core_nodes.IsaacSimulationGate",
                "IsaacRunOneSimulationFrame" : "omni.isaac.core_nodes.OgnIsaacRunOneSimulationFrame",
                "Context" : "omni.isaac.ros2_bridge.ROS2Context",
                # single camera
                "CreateRenderProduct" : "omni.isaac.core_nodes.IsaacCreateRenderProduct",
                "PublishRGBImage" : "omni.isaac.ros2_bridge.ROS2CameraHelper",
                "PublishDetectInfo" : "omni.isaac.ros2_bridge.ROS2CameraHelper",
                "PublishSegmentnfo" :  "omni.isaac.ros2_bridge.ROS2CameraHelper",
            }
            
        self._node_factory.create_node("OnPlaybackTick", "omni.graph.action.OnPlaybackTick") \
                        .add_connection("outputs:tick",  "IsaacSimulationGate.inputs:execIn") 
                
        self._node_factory.create_node("IsaacSimulationGate", ros_nodes["IsaacSimulationGate"]) \
            .add_connection("outputs:execOut", "IsaacRunOneSimulationFrame.inputs:execIn") \
            .set_value("inputs:step", 4) 

        self._node_factory.create_node("IsaacRunOneSimulationFrame", ros_nodes["IsaacRunOneSimulationFrame"]) \
            .add_connection("outputs:step", "CreateRenderProduct.inputs:execIn") 

        self._node_factory.create_node("Context", ros_nodes["Context"]) \
            .add_connection("outputs:context", "PublishRGBImage.inputs:context") \
            .add_connection("outputs:context", "PublishDetectInfo.inputs:context") \
            .add_connection("outputs:context", "PublishSegmentnfo.inputs:context") 
            
        # single camera
        self._node_factory.create_node("CreateRenderProduct", ros_nodes["CreateRenderProduct"]) \
            .add_connection("outputs:execOut", "PublishRGBImage.inputs:execIn") \
            .add_connection("outputs:renderProductPath", "PublishRGBImage.inputs:renderProductPath") \
            .add_connection("outputs:execOut", "PublishDetectInfo.inputs:execIn") \
            .add_connection("outputs:renderProductPath", "PublishDetectInfo.inputs:renderProductPath") \
            .add_connection("outputs:execOut", "PublishSegmentnfo.inputs:execIn") \
            .add_connection("outputs:renderProductPath", "PublishSegmentnfo.inputs:renderProductPath") \
            .set_value("inputs:cameraPrim", usdrt.Sdf.Path(self.camera_prim_path))     
        
        self._node_factory.create_node("PublishRGBImage", ros_nodes["PublishRGBImage"]) \
            .set_value("inputs:topicName", "/Isaac" + RGB_TOPIC)
            
        self._node_factory.create_node("PublishDetectInfo", ros_nodes["PublishDetectInfo"]) \
            .set_value("inputs:enableSemanticLabels", True) \
            .set_value("inputs:semanticLabelsTopicName", DETECT_TOPIC  + "/class_name") \
            .set_value("inputs:type", "bbox_2d_tight") \
            .set_value("inputs:topicName", DETECT_TOPIC)
        
        self._node_factory.create_node("PublishSegmentnfo", ros_nodes["PublishSegmentnfo"]) \
            .set_value("inputs:enableSemanticLabels", True) \
            .set_value("inputs:semanticLabelsTopicName", SEGMENT_TOPIC  + "/class_name") \
            .set_value("inputs:type", "semantic_segmentation") \
            .set_value("inputs:topicName", "/Isaac" + SEGMENT_TOPIC)
                        
    def create_graph(self):
        global ROS_SUCCESS, ROS_GRAPH, ISAACSIM_VERSION

        if ROS_SUCCESS and ROS_GRAPH is None:
            self.setup()

            nodes_data = [node.to_dict() for node in self._node_factory.get_all_nodes()]
            graph_content = {
                self._keys.CREATE_VARIABLES: self._variable_factory.get_all_variables(),
                self._keys.CREATE_NODES: [(node['name'], node['type']) for node in nodes_data],
                self._keys.CREATE_ATTRIBUTES: [attr for node in nodes_data for attr in node['attributes']],
                self._keys.SET_VALUES: [value for node in nodes_data for value in node['values']],
                self._keys.CONNECT: [conn for node in nodes_data for conn in node['connections']],
            }
            
            try:      
                (ROS_GRAPH, nodes, prims, name_to_object_map) =  og.Controller.edit(
                    {"graph_path": self.get_graph_path(), "evaluator_name": "execution"},
                    graph_content
                )
                # Set default values for variables
                for var_name, default_value in self._variable_factory.default_values.items():
                    og.GraphController.set_variable_default_value(variable_id=(ROS_GRAPH, var_name), value=default_value)
                print("[ROS Graph] Initializing ROS Graph Success ...")
            except Exception as e:
                print(e)