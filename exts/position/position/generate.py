import time
import omni.usd
import omni.kit.commands
import random
import asyncio
import numpy as np


import usdrt.Sdf
import matplotlib.pyplot as plt
import omni.replicator.core as rep
import omni.syntheticdata as sd
from pxr import UsdPhysics, Sdf, UsdGeom, Usd, Gf
from contextlib import contextmanager
from semantics.schema.editor import remove_prim_semantics
try:
    from shapely.geometry import Polygon, MultiPoint, Point, box
except ImportError:
    print("shapely not found. Attempting to install...")
    omni.kit.pipapi.install("shapely")
    from shapely.geometry import Polygon, MultiPoint, Point, box


# Increase subframes if shadows/ghosting appears of moving objects
# See known issues: https://docs.omniverse.nvidia.com/prod_extensions/prod_extensions/ext_replicator.html#known-issues
rep.settings.carb_settings("/omni/replicator/RTSubframes", 4)




@contextmanager
def manage_rigid_body_api(prim, status):
    """
    Context manager to enable/disable RigidBodyAPI for a given prim.
    Also sets initial velocity if RigidBody is applied.
   
    Args:
        prim (Usd.Prim): Target USD prim
        status (bool): Whether to re-enable rigid body after context
   
    Yields:
        UsdPhysics.RigidBodyAPI or None
    """
    rigid_body_api = UsdPhysics.RigidBodyAPI.Apply(prim)
    if not rigid_body_api:
        print(f"No RigidBody found at {prim.GetPath()}")
        yield None
        return


    # Set initial linear velocity
    rigid_body_api.CreateVelocityAttr(Gf.Vec3f(0, 0, -0.5))


    try:
        # Disable RigidBody before processing
        rigid_body_api.GetRigidBodyEnabledAttr().Set(False)
        yield rigid_body_api
    finally:
        # Re-enable RigidBody if requested
        if status:
            rigid_body_api.GetRigidBodyEnabledAttr().Set(True)


@contextmanager
def manage_collision_api(prim, status):
    """
    Context manager to enable/disable CollisionAPI for a given prim.
   
    Args:
        prim (Usd.Prim): The target USD Prim.
        status (bool): Whether to re-enable CollisionAPI after context.
       
    Yields:
        collision_api (UsdPhysics.CollisionAPI or None)
    """
    collision_api = UsdPhysics.CollisionAPI.Apply(prim)
    if not collision_api:
        print(f"No CollisionAPI found at {prim.GetPath()}")
        yield None
        return


    try:
        # Disable collision before processing
        collision_api.GetCollisionEnabledAttr().Set(False)
        yield collision_api
    finally:
        # Re-enable collision if requested
        if status:
            collision_api.GetCollisionEnabledAttr().Set(True)
           
class GenerateUSD:
    def __init__(self, extension_id, ui_instance):
        self._ext_id = extension_id
        self._ext_path = omni.kit.app.get_app().get_extension_manager().get_extension_path(self._ext_id)
        self._ui_instance = ui_instance
        self.cam = None
        self.lights = None


        self.__prims_infos = {}


    @staticmethod
    def _check_prim_valid(prim_path) -> bool:
        stage = omni.usd.get_context().get_stage()
        prim = stage.GetPrimAtPath(prim_path)
        if prim_path and prim.IsValid():
            print(f"Warning: Prim at path {prim_path} is exist.")
            return True
        return False
       
    def create_camera(self, position, rotation, look_at) -> None:
        print('generate camera at position:', position, 'rotation:', rotation, 'look_at:', look_at)
        if self.cam and self._check_prim_valid(self.cam):
            prim = rep.get.prim_at_path(self.cam)
            with prim :
                rep.modify.pose(position=position, rotation=rotation, look_at=look_at)
        else:
            cam = rep.create.camera(position=position, rotation=rotation, look_at=look_at,
                                    clipping_range=(0.1, 1000000), name='MainCamera')
            self.cam = str((cam.get_output_prims().get("prims", [])[0]).GetPath())


    def create_randomizer_light(self, light_type: str="rect", light_nums: int = 6, exposure: int = 10) -> None:
        if self.lights:
            with self.lights:
                rep.modify.pose(
                    position=rep.distribution.uniform((-100, -100, 170), (100, 100, 300)),
                    scale=rep.distribution.uniform(50, 100),
                )
                rep.modify.attribute("colorTemperature", rep.distribution.uniform(3500, 9500))
                rep.modify.attribute("intensity", rep.distribution.uniform(2000, 10000))
                rep.modify.attribute("exposure", rep.distribution.uniform(0, 2))
                if light_nums >= 1:
                    # Create a list where exactly one light is guaranteed to be on
                    # First create a list of all False
                    visibility_list = [False] * light_nums
                   
                    # Then randomly select one to be True
                    visible_index = random.randint(0, light_nums-1)
                    visibility_list[visible_index] = True
                   
                    # For the remaining lights, randomly set visibility
                    for i in range(light_nums):
                        if i != visible_index and random.random() < 0.5:  # 33% chance to be visible
                            visibility_list[i] = True
                    rep.modify.visibility(visibility_list)
                else:
                    rep.modify.visibility([True])
        else:
            self.lights = rep.create.light(
                light_type=light_type,
                position=rep.distribution.uniform((-100, 50, 100), (500, 50, 100)),
                exposure = exposure,
                count=light_nums,
            )


    def create_prim(self, url, prim_path):
        if not self._check_prim_valid(prim_path):
            omni.kit.commands.execute(
                'CreatePayload',
                usd_context=omni.usd.get_context(),
                path_to=prim_path,
                asset_path=url,
                instanceable=False
            )


    def transform_prims(self, prim_path, translation, scale=[0.01, 0.01, 0.01], rotation = [0.0, 0.0, 0.0]):
        if self._check_prim_valid(prim_path):
            omni.kit.commands.execute('TransformMultiPrimsSRTCpp',
                count=1,
                paths=[prim_path],
                new_translations=translation,
                new_rotation_eulers=rotation,
                new_rotation_orders=[0, 1, 2],
                new_scales=scale,
                old_translations=[0.0, 0.0, 0.0],
                old_rotation_eulers=[0.0, 0.0, 0.0],
                old_rotation_orders=[0, 1, 2],
                old_scales=[0.01, 0.01, 0.01],
                usd_context_name='',
                time_code=0.0
            )


    # TODO:
    def set_prim_color(self, prim_paths, color):
        for path in prim_paths:
            stage = omni.usd.get_context().get_stage()
            prim = stage.GetPrimAtPath(f"{path}/Cube")
            if prim and prim.IsValid():
                geom = UsdGeom.Gprim(prim)
                geom.GetDisplayColorAttr().Set([Gf.Vec3f(color)])
        else:
            print(f"Prim {path} not found or invalid.")


    def get_corners(self, min_corner, max_corner):
        """Generate the four corners of a bounding box"""
        return [
            (-min_corner[1], -min_corner[0]),  # Bottom-left
            (-min_corner[1], -max_corner[0]),  # Bottom-right
            (-max_corner[1], -max_corner[0]),  # Top-right
            (-max_corner[1], -min_corner[0])   # Top-left
        ]
   
    def get_bbox(self, prim_path):
        new_bbox = omni.usd.get_context().compute_path_world_bounding_box(prim_path)
        min_corner, max_corner = new_bbox  # Ensure `new_bbox` is a tuple with exactly 2 elements
        return min_corner, max_corner


    def expand_bbox(self, bbox, margin):
        min_corner, max_corner = bbox
        min_x, min_y, _ = min_corner
        max_x, max_y, _ = max_corner
        min_x -= margin
        min_y -= margin
        max_x += margin
        max_y += margin
        return (min_x, min_y), (max_x, max_y)
   
    def check_overlap(self, bbox1, bbox2, margin=0.0):
        """Check overlap between two bounding boxes with an optional margin."""
        # Expand both bounding boxes
        bbox1_expanded = self.expand_bbox(bbox1, margin)
        bbox2_expanded = self.expand_bbox(bbox2, margin)


        # Create polygons from expanded bounding boxes
        poly1 = Polygon([(bbox1_expanded[0][0], bbox1_expanded[0][1]),
                        (bbox1_expanded[1][0], bbox1_expanded[0][1]),
                        (bbox1_expanded[1][0], bbox1_expanded[1][1]),
                        (bbox1_expanded[0][0], bbox1_expanded[1][1])])
        poly2 = Polygon([(bbox2_expanded[0][0], bbox2_expanded[0][1]),
                        (bbox2_expanded[1][0], bbox2_expanded[0][1]),
                        (bbox2_expanded[1][0], bbox2_expanded[1][1]),
                        (bbox2_expanded[0][0], bbox2_expanded[1][1])])
       
        return poly1.intersects(poly2)


    def generate_random_point(self, polygon):
        """Generate a single random point within a Shapely polygon."""
        minx, miny, maxx, maxy = polygon.bounds
        while True:
            p = Point(np.random.uniform(minx, maxx), np.random.uniform(miny, maxy))
            if polygon.contains(p):
                return p
           
    def generate_intersections(self, intersections, asset_path):
        intersections_path = []
        # Create and place a prim at each intersection
        for idx, point in enumerate(intersections):
            prim_path = f"/World/intersections_{idx+1}"
            self.create_prim(asset_path, prim_path)          
            self.transform_prims(prim_path, [float(point[0]), float(point[1]), float(3)], scale=[0.5, 0.5, 6])
            intersections_path.append(prim_path)


        return intersections_path


    def generate_all_usd(self, urls):
        prim_path_list = []
        # Create and place random prims in the bounding box area
        for url in urls:
            url_name = url.split('/')[-1].split('.')[0]  # Extract the file name without extension
            prim_path = f'/World/{url_name}'
            self.create_prim(url, prim_path)
            prim_path_list.append(prim_path)
        return prim_path_list
   
    def get_child_path(self, prim_path):
        stage = omni.usd.get_context().get_stage()
        prim = stage.GetPrimAtPath(f'{prim_path}/Ref')
        for child in prim.GetAllChildren():
            path_string = child.GetPath().pathString
            if 'Forklift' in path_string or 'steeldrum' in path_string:
                return True
        return False


    def random_positions(self, polygon, existing_bboxes, place_points, prim_path,
                         overlap_status, rigid_status):
        max_attempts = 20  # Maximum attempts to place the object without overlap
        attempt = 0
        while attempt < max_attempts:
            attempt += 1
            point = self.generate_random_point(polygon)
            if rigid_status:
                position_z = random.randint(0, 3)
            else:
                position_z = 0
            rotation_z = random.randint(-360, 360)


            if self.get_child_path(prim_path):
                self.transform_prims(prim_path, [point.x, point.y, position_z], scale= [1, 1, 1], rotation = [0.0, 0.0, rotation_z])
            else:
                self.transform_prims(prim_path, [point.x, point.y, position_z], rotation = [0.0, 0.0, rotation_z])
            bbox = self.get_bbox(prim_path)
           
            # Check if the new bounding box overlaps with any existing ones
            if not any(self.check_overlap(bbox, existing_bbox, 0.25) for existing_bbox in existing_bboxes) or overlap_status:
                # If no overlap, append bbox and place point
                existing_bboxes.append(bbox)
                place_points.append(point)
                print(f"✅ [{prim_path}] successfully placed. \n"
                      f"    -> Rotation: {rotation_z} degree.  \n"
                      f"    -> Position: {point}.")
                return existing_bboxes, place_points  
            print(f"{prim_path} overlap detected. Attempt {attempt}")
        # If not placed after max attempts, show a warning
        print(f"Warning: Could not place {prim_path} without overlap after {max_attempts} attempts.")
        return existing_bboxes, place_points
   
    def translate_all_usd(self, intersections_path_list, existing_bboxes, intersections,
                          overlap_status = False, rigid_status=False):
        if not self.__prims_infos:
            print(f"Warning: No Object Prims is exist.")
            return [], [], 0, Polygon()
       
        place_points = []
        existing_bboxes = []
        for intersections_path in intersections_path_list:
            existing_bboxes.append(self.get_bbox(intersections_path))


        polygon = MultiPoint(intersections).convex_hull
        # polygon = Polygon([(p[0], p[1]) for p in sorted_intersections])
        filtered_prims = self.filter_prims_by_bbox(polygon, [*self.__prims_infos])
        print(f"{filtered_prims} in Intersection")


        existing_bboxes.extend(self.get_bbox(prim) for prim in filtered_prims)
        stage = omni.usd.get_context().get_stage()
        for label, prims in self.__prims_infos.items():
            for prim_path in prims:
                prim = stage.GetPrimAtPath(prim_path)
                if not self._check_prim_valid(prim_path):
                    print(f"Prim at {prim_path} is not valid")
                    continue


                print(f"\n👉 Processing [{label}] for prims: {[prim_path]}")
                # Use the context manager to handle RigidBodyAPI/CollisionAPI
                with manage_rigid_body_api(prim, rigid_status) as rigid_body_api, \
                    manage_collision_api(prim, rigid_status) as collision_api:
                   
                    existing_bboxes, place_points = self.random_positions(
                        polygon, existing_bboxes, place_points, prim_path, overlap_status, rigid_status
                    )


        return existing_bboxes, place_points, len(filtered_prims), polygon


    def plot_all_usd(self, existing_bboxes, place_points, num, polygon) -> bool:
        def plot_quadrilateral(ax, points, color='blue', label=None):
            """Plot a quadrilateral defined by 4 points"""
            polygon = plt.Polygon(points, fill=True, facecolor=color, edgecolor=color, alpha=0.5, label=label)
            ax.add_patch(polygon)


        if not self.__prims_infos:
            print(f"Warning: No Object Prims is exist.")
            return False
       
        # Plot the bounding boxes
        fig, ax = plt.subplots()
        print(len(existing_bboxes))
        # Plot the bounding boxes
        for idx, bbox in enumerate(existing_bboxes):
            min_corner, max_corner = self.expand_bbox(bbox, 0.05)
            corners = self.get_corners(min_corner, max_corner)
            color = 'blue' if idx < 4 else 'red' if idx < 4 + int(num) else 'green'
            plot_quadrilateral(ax, corners, color)
           
        all_x_coords = [corner[0] for bbox in existing_bboxes for corner in self.get_corners(*bbox)]
        all_y_coords = [corner[1] for bbox in existing_bboxes for corner in self.get_corners(*bbox)]
        x_points = [-point.y for point in place_points]
        y_points = [-point.x for point in place_points]
        x, y = polygon.exterior.xy
        x = -np.array(x)
        y = -np.array(y)
        ax.plot(y, x, 'b-', linewidth=2)  
        ax.fill(y, x, color='lightblue', alpha=0.3)
        ax.scatter(x_points, y_points, color='red', s=5)
        ax.set_xlim(min(all_x_coords) - 1, max(all_x_coords) + 1)
        ax.set_ylim(max(all_y_coords) + 1, min(all_y_coords) - 1)
        ax.set_aspect('equal')
        plt.savefig(f'{self._ext_path}/data/img.png')
        return True


    def filter_prims_by_bbox(self, intersect_poly, url_name):
        if not intersect_poly.is_valid:
            intersect_poly = intersect_poly.convex_hull
           
        prim_paths_in_range = []
        excluded_keywords = {'Environment', 'OmniverseKit', 'World', 'intersections', 'Orchestrator',
                             'Render', 'GroundPlane', 'Looks', 'Mesh', 'Replicator',
                             'PhysicsScene', 'physicsScene', 'ActionGraph'}  
        excluded_keywords.update(url_name)
        stage = omni.usd.get_context().get_stage()
        for prim in stage.Traverse():
            prim_path_str = prim.GetPath().pathString


            if any(keyword in prim_path_str for keyword in excluded_keywords):
                continue
            if UsdGeom.Xform(prim):
                continue
            min_corner, max_corner = self.get_bbox(prim_path_str)
            prim_bbox = box(min_corner[0], min_corner[1], max_corner[0], max_corner[1])
            if prim_bbox.intersects(intersect_poly):
                prim_paths_in_range.append(prim_path_str)
        return prim_paths_in_range
   
    async def create_object_with_semantics(self, urls) -> None:
        for url in urls:
            # classname = url.split("/")[-1].split(".")[0].split("_")[0]
            # if os.name == 'nt':  # Windows
            #     classname = url.split("\\")[-1].split(".")[0].split("_")[0]
            # else:  # Unix-like (Linux/macOS)
            #     classname = url.split("/")[-1].split(".")[0].split("_")[0]
            classname = url.split("/")[-1].split(".")[0].split("_")[0]
            print('classname', classname)
            obj = rep.create.from_usd(url)


            prim = obj.get_output_prims().get("prims", [])[0]
            if prim:
                def get_all_prim_paths(prim):
                    """ 遞迴獲取所有子 Prim 的路徑（支援多層巢狀） """
                    if prim:
                        prim_paths = [str(prim.GetPath())]  # 先記錄當前 Prim 的路徑
                        for child in prim.GetChildren():   # 遍歷當前 Prim 的子 Prim
                            prim_paths.extend(get_all_prim_paths(child))  # 遞迴獲取子節點
                        return prim_paths
                    return []
           
                # 取得加載的物件的所有子 Prim
                all_prim_sub_paths = get_all_prim_paths(prim)
                print('prims:', all_prim_sub_paths)
                for path in all_prim_sub_paths:
                    _prim = omni.usd.get_prim_at_path(path)
                    _result = remove_prim_semantics(_prim) # To remove all semantics
                    if _result: print(f"results:{_result}")
               
                with obj:
                    rep.modify.semantics([("class", classname)])


                if classname not in self.__prims_infos.keys():
                    self.__prims_infos.update({classname: []})
                self.__prims_infos[classname].append(str(prim.GetPath()))
                # await asyncio.sleep(0.01)


        class_filter = "|".join([f"{name}" for name in self.__prims_infos.keys()])
        print('Setting semantic filter: class',class_filter)
        sd.SyntheticData.Get().set_instance_mapping_semantic_filter(f"class:{class_filter}")




    # async def get_bounding_box_data(self):
    #     camera_path = "/OmniverseKit_Persp"
    #     rp = rep.create.render_product(camera_path, resolution=(1920, 1080))
    #     # cam = rep.create.camera(position=(500,500,500))
    #     # rp = rep.create.render_product(cam, resolution=(1920, 1080))


    #     bbox_2d_tight = rep.AnnotatorRegistry.get_annotator("bounding_box_2d_tight")
    #     bbox_2d_tight.attach(rp)


    #     await rep.orchestrator.step_async()
    #     data = bbox_2d_tight.get_data()
    #     print("Bounding Box Data:", data['info']['idToLabels'])
    #     print("Bounding Box Data :", data['data']['x_min'], data['data']['x_max'], data['data']['y_min'], data['data']['y_max'])
   





