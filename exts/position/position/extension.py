import asyncio
import omni.ext
import omni.ui as ui
import omni.kit.app
import threading
import random
import omni.replicator.core as rep
import os
from pxr import UsdPhysics, Sdf, UsdGeom, Usd, Gf
from typing import *
from pathlib import Path


from .ui import RandomPositionUI, ISAACSIM_VERSION
from .generate import GenerateUSD, MultiPoint
# from .ros2Node import run_ros_backend, create_ros_action_graph
from .ros2Node import run_ros_backend, ImageActionGraph


class RandomPositionExtension(omni.ext.IExt):
    def on_startup(self, ext_id):
        self._ext_id = ext_id


        ext_manager = omni.kit.app.get_app().get_extension_manager()
        ext_manager.set_extension_enabled_immediate("omni.isaac.ros2_bridge", True)
        self.ext_path = ext_manager.get_extension_path(self._ext_id)
        print(f"[ext.randomPosition] ext load path: {self.ext_path}")
        print("[ext.randomPosition] ext UI startup.")
        self._ui = RandomPositionUI(width=600, height=450, controller=self)
        self._timeline = omni.timeline.get_timeline_interface()


        self.central_x= None
        self.central_y= None
        self.min_x, self.min_y = None, None
        self.max_x, self.max_y = None, None
        self.generate = GenerateUSD(self._ext_id, self._ui)
        self.intersections_path_list, self.intersections, self.existing_bboxes = [], [], []


        root_folder = Path(self.ext_path) / "assert"
        print(f"[ext.randomPosition] ext root folder: {root_folder}")
        self.usd_path_mapping = self.get_omniverse_usd_files(root_folder)
        #self.usd_path_mapping = {'WetFloorSign_A01_PR_NVD_01': 'C:/Users/ellie/Documents/random_position/random_position/exts/position/data/Collected_WetFloorSign_A01_PR_NVD_01/omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/DigitalTwin/Assets/Warehouse/Safety/Floor_Signs/WetFloor_A/WetFloorSign_A01_PR_NVD_01.usd', 'TrafficCone_A07_71cm_PR_V_NVD_01': 'C:/Users/ellie/Documents/random_position/random_position/exts/position/data/Collected_TrafficCone_A07_71cm_PR_V_NVD_01/omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/DigitalTwin/Assets/Warehouse/Safety/Cones/Traffic/TrafficCone_A07_71cm_PR_V_NVD_01.usd', 'TrafficCone.material': 'C:/Users/ellie/Documents/random_position/random_position/exts/position/data/Collected_TrafficCone_A07_71cm_PR_V_NVD_01/omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/DigitalTwin/Assets/Warehouse/Safety/Cones/Traffic/materials/TrafficCone.material.usd', 'CUsersellieDocumentsrandom_positi': 'C:/Users/ellie/Documents/random_position/random_position/exts/position/data/Collected_steeldrum_a02/omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/DigitalTwin/Assets/Warehouse/Storage/Drums/Steel_A/CUsersellieDocumentsrandom_positi.usd', 'RecycledWoodPallet_A04_PR_NVD_01': 'C:/Users/ellie/Documents/random_position/random_position/exts/position/data/Collected_RecycledWoodPallet_A04_PR_NVD_01/omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/DigitalTwin/Assets/Warehouse/Shipping/Pallets/Wood/Recycled_A/RecycledWoodPallet_A04_PR_NVD_01.usd', 'RackablePallet_A02_PR_V_NVD_01': 'C:/Users/ellie/Documents/random_position/random_position/exts/position/data/Collected_RackablePallet_A02_PR_V_NVD_01/omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/DigitalTwin/Assets/Warehouse/Shipping/Pallets/Plastic/Rackable_A/RackablePallet_A02_PR_V_NVD_01.usd', 'OakTableLarge': 'C:/Users/ellie/Documents/random_position/random_position/exts/position/data/Collected_OakTableLarge/omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/ArchVis/Commercial/Tables/OakTableLarge.usd', 'Forklift_C01_PR_V_NVD_01': 'C:/Users/ellie/Documents/random_position/random_position/exts/position/data/Collected_forklift/omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/DigitalTwin/Assets/Warehouse/Equipment/Forklifts/Forklift_C/Forklift_C01_PR_V_NVD_01.usd', 'Cardbox_B2': 'C:/Users/ellie/Documents/random_position/random_position/exts/position/data/Collected_Cardbox_B2/omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/ArchVis/Industrial/Containers/Cardboard/Cardbox_B2.usd', 'Box_A09_40x30x23cm_PR_V_NVD_01': 'C:/Users/ellie/Documents/random_position/random_position/exts/position/data/Collected_CardBox/omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/DigitalTwin/Assets/Warehouse/Storage/Boxes/Box_A/Box_A09_40x30x23cm_PR_V_NVD_01.usd'}


       
        self._thread = threading.Thread(target=run_ros_backend, args=(self._timeline, self._ui))
        self._thread.start()
        self._timeline_subscription = self._timeline.get_timeline_event_stream().create_subscription_to_pop(
            self._on_timeline_event
        )
       
    def _on_timeline_event(self, event):
        if event.type == int(omni.timeline.TimelineEventType.PLAY):
            # This happens when you click START
            print("Simulation started!")
            self._on_simulation_start()
           
        elif event.type == int(omni.timeline.TimelineEventType.STOP):
            # This happens when you click STOP
            print("Simulation stopped!")
            self._on_simulation_stop()


    def _on_simulation_start(self):
        stage = omni.usd.get_context().get_stage()
        for intersection_prim in self.intersections_path_list:
            prim = stage.GetPrimAtPath(intersection_prim)
            if prim:
                attr = prim.GetAttribute("visibility")
                attr.Set("invisible")


    def _on_simulation_stop(self):
        stage = omni.usd.get_context().get_stage()
        for intersection_prim in self.intersections_path_list:
            prim = stage.GetPrimAtPath(intersection_prim)
            if prim:
                attr = prim.GetAttribute("visibility")
                attr.Set("inherited")


    def on_shutdown(self):
        print("[ext.create.camera] ext create camera shutdown.")
       
        if self._ui:
            self._ui.teardown()
            self._ui.destroy()
            self._ui = None


        self._timeline.stop()
        if self._thread.is_alive():
            self._thread.join()


    async def on_click_generate_intersections(self, intersections: List[Tuple]):
        asset_path = f"http://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/Isaac/2023.1.1/Isaac/Props/Shapes/cube.usd"
        # asset_path = os.path.join(self.ext_path, "data", "cube.usd")
        self.intersections = intersections
        self.intersections_path_list = self.generate.generate_intersections(self.intersections, asset_path)
        self.generate.set_prim_color(self.intersections_path_list, (0,0,1))
       
        # TOOD:
        print("[ext.create.camera] ext create camera startup.")
        # if self.generate.cam:
        #     omni.kit.commands.execute('DeletePrims',
        #         paths=[Sdf.Path(self.generate.cam)],
        #         destructive=False)
        #     self.generate.cam = None
        polygon = MultiPoint(intersections).convex_hull
        min_x, min_y, max_x, max_y = polygon.bounds
        self.min_x, self.min_y = min_x, min_y
        self.max_x, self.max_y = max_x, max_y


        # Get height range from UI
        height_range = self._ui.get_height_range()
        pos_x=random.uniform(min_x-1, max_x+1)
        pos_y=random.uniform(min_y-1, max_y+1)
        pos_z = random.uniform(height_range["min"], height_range["max"])


        self.generate.create_camera(position=(pos_x, pos_y, pos_z), rotation=None,
                            look_at=(polygon.centroid.x,polygon.centroid.y, 0))


        # Get focal length range from UI
        focal_range = self._ui.get_focal_length_range()
        focal_length = random.uniform(focal_range["min"], focal_range["max"])
        omni.kit.commands.execute('ChangeProperty',
            prop_path=Sdf.Path('/Replicator/MainCamera_Xform/MainCamera.focalLength'),
            value=focal_length,
            prev=0,
            usd_context_name=omni.usd.get_context().get_stage())
       
        self.central_x= polygon.centroid.x
        self.central_y= polygon.centroid.y
        self.generate.create_randomizer_light()


        prim_path = self.generate.cam
        await omni.kit.app.get_app().next_update_async()
        # create_ros_action_graph(prim_path)
        camera_action_graph = ImageActionGraph(prim_path)
        camera_action_graph.create_graph()
        await omni.kit.app.get_app().next_update_async()


    def get_selected_usd_urls(self):
        """根據 UI 選擇獲取 USD 文件路徑列表"""
        selected_keys = self._ui.get_selected_usd_files()
        urls = []
       
        for key in selected_keys:
            if key in self.usd_path_mapping:
                urls.append(self.usd_path_mapping[key])
                print(f"Selected USD: {key}")
       
        if not urls:
            print("Warning: No USD files selected!")
            self._ui.set_area_label("WARN: No USD files selected. Please select at least one USD file.", 'orange')
       
        return urls


    async def on_click_generate_usd(self):
        # 獲取用戶選擇的 USD 文件
        urls = self.get_selected_usd_urls()
       
        if not urls:
            return  # 如果沒有選擇任何文件，直接返回


        if self.intersections_path_list:
            self._timeline.pause()


            await self.generate.create_object_with_semantics(urls)
            await asyncio.sleep(2)
            await self.on_click_random_position()
           
            # 顯示生成的 USD 文件數量
            selected_count = len(urls)
            self._ui.set_area_label(f"Generated {selected_count} USD file(s) successfully.", "green")
        else:
            self._ui.set_area_label("WARN: No find Areas. Please generate intersections first.",'orange')
        await omni.kit.app.get_app().next_update_async()


    async def on_click_random_position(self):
        self._timeline.pause()
        await asyncio.sleep(0.5)


       
        self.generate.create_randomizer_light()


        self.existing_bboxes, place_points, filtered_prims_num, polygon = \
            self.generate.translate_all_usd(self.intersections_path_list, self.existing_bboxes, self.intersections,
                                            overlap_status = self._ui.is_on["overlap"], rigid_status=self._ui.is_on["rigidBody"])
        if not self.generate.plot_all_usd(self.existing_bboxes, place_points, filtered_prims_num, polygon):
            self._ui.set_area_label("WARN: No find usd. Please generate usd first.",'orange')
        self._timeline.play()


        # self.generate.create_camera(position=(random_x, random_y, random_z), rotation=None,
        #                             tagert=(int(polygon.centroid.x), int(polygon.centroid.y), 2))
        # # asyncio.ensure_future(self.generate.get_bounding_box_data())
        # # asyncio.ensure_future(get_bounding_box_data())
        # await asyncio.sleep(1)
        # await omni.kit.app.get_app().next_update_async()
       
        self._timeline.play()
   
    def get_omniverse_usd_files(self, root_folder: Optional[str] = None):
        """
        return the relative paths of all USD files in the given root folder (but just the valid ones)
        """
        root_path = Path(root_folder)
        usd_files = {}


        if root_path.is_dir():
            if os.name == 'nt':  # Windows
                for usd_file in root_path.rglob("*.usd"):
                    file_path_str = str(usd_file).replace('\\', '/').lower()  
                    if "omniverse" in file_path_str:
                        file_name = usd_file.stem
                        absolute_path = str(usd_file.resolve()).replace('\\', '/')  
                        usd_files[file_name] = absolute_path
            else:  # macOS or Linux
                for usd_file in root_path.rglob("*.usd"):
                    file_path_str = str(usd_file).lower()  
                    if "omniverse" in file_path_str:
                        file_name = usd_file.stem
                        absolute_path = str(usd_file.resolve())  
                        usd_files[file_name] = absolute_path
        else:
            urls = [
                "http://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/Isaac/4.2/Isaac/Props/Forklift/forklift.usd",
                "http://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/DigitalTwin/Assets/Warehouse/Shipping/Pallets/Wood/Recycled_A/RecycledWoodPallet_A04_PR_NVD_01.usd",
                "http://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/DigitalTwin/Assets/Warehouse/Shipping/Pallets/Plastic/Rackable_A/RackablePallet_A02_PR_V_NVD_01.usd",
                # "http://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/DigitalTwin/Assets/Warehouse/Equipment/Pallet_Trucks/Scale_A/PalletTruckScale_A01_PR_NVD_01.usd",
                "http://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/DigitalTwin/Assets/Warehouse/Safety/Floor_Signs/WetFloor_A/WetFloorSign_A01_PR_NVD_01.usd",
                "http://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/DigitalTwin/Assets/Warehouse/Safety/Cones/Traffic/TrafficCone_A07_71cm_PR_V_NVD_01.usd",
                "http://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/ArchVis/Industrial/Containers/Cardboard/Cardbox_B2.usd",
                "https://omniverse-content-staging.s3.us-west-2.amazonaws.com/Assets/simready_content/common_assets/props/steeldrum_a02/steeldrum_a02.usd"
            ]
            for url in urls:
                file_path = Path(url)
                file_name = file_path.name
                usd_files[file_name] = url


        return usd_files
    async def on_click_refresh_intersections(self):
        """Refresh intersection coordinates from manually dragged prims in the scene"""
        if not self.intersections_path_list:
            self._ui.set_area_label("WARN: No intersections found in scene.", 'orange')
            return
        
        stage = omni.usd.get_context().get_stage()
        new_coordinates = []
        
        try:
            for prim_path in self.intersections_path_list:
                prim = stage.GetPrimAtPath(prim_path)
                if prim:
                    # Get the translation attribute
                    xform = UsdGeom.Xform(prim)
                    if xform:
                        transform_attr = xform.GetLocalTransformation()
                        # Extract translation from the transformation matrix
                        translation = transform_attr.ExtractTranslation()
                        new_coordinates.append((float(translation[0]), float(translation[1]), float(translation[2])))
                    else:
                        # Fallback: try to get translate attribute directly
                        translate_attr = prim.GetAttribute("xformOp:translate")
                        if translate_attr:
                            translate_value = translate_attr.Get()
                            if translate_value:
                                new_coordinates.append((float(translate_value[0]), float(translate_value[1]), float(translate_value[2])))
                        else:
                            # If no transform found, keep original coordinate
                            if len(self.intersections) > len(new_coordinates):
                                original_coord = self.intersections[len(new_coordinates)]
                                new_coordinates.append(original_coord)
                else:
                    self._ui.set_area_label(f"WARN: Intersection prim not found: {prim_path}", 'orange')
                    return
            
            if len(new_coordinates) == 4:
                # Update the UI with new coordinates
                self._ui.update_coordinate_inputs(new_coordinates)
                
                # Update internal intersections data
                self.intersections = new_coordinates
                
                # Recalculate bounds
                from .generate import MultiPoint
                polygon = MultiPoint(new_coordinates).convex_hull
                min_x, min_y, max_x, max_y = polygon.bounds
                self.min_x, self.min_y = min_x, min_y
                self.max_x, self.max_y = max_x, max_y
                self.central_x = polygon.centroid.x
                self.central_y = polygon.centroid.y
                
                self._ui.set_area_label("Coordinates successfully refreshed from scene!", "green")
            else:
                self._ui.set_area_label(f"WARN: Expected 4 coordinates, found {len(new_coordinates)}", 'orange')
                
        except Exception as e:
            print(f"Error refreshing coordinates: {e}")
            self._ui.set_area_label(f"ERROR: Failed to refresh coordinates: {str(e)}", 'red')


# async def get_bounding_box_data():


#     camera_path = "/OmniverseKit_Persp"
#     rp = rep.create.render_product(camera_path, resolution=(1920, 1080))
#     # cam = rep.create.camera(position=(500,500,500))
#     # rp = rep.create.render_product(cam, resolution=(1920, 1080))
#     # cam = rep.create.camera(position=(10, 0, 2), rotation=(0, -3.6, 0))
#     # rp = rep.create.render_product(cam, resolution=(1920, 1080))


#     bbox_2d_tight = rep.AnnotatorRegistry.get_annotator("bounding_box_2d_tight")
#     bbox_2d_tight.attach(rp)


#     await rep.orchestrator.step_async()


#     data = bbox_2d_tight.get_data()
#     print("Bounding Box Data:", data['info']['idToLabels'])
#     print("Bounding Box Data :", data['data']['x_min'], data['data']['x_max'], data['data']['y_min'], data['data']['y_max'])





