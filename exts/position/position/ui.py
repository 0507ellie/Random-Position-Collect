import omni.ui as ui
import asyncio
from .css_setting import *
from .ros2Node import ISAACSIM_VERSION


class RandomPositionUI(ui.Window):
    def __init__(self, title: str = "Random Position", controller = None, **kwargs) -> None:
        super().__init__(title, **kwargs)
        self._controller = controller
        self.coordinates = [(0, 0, 0) for _ in range(4)]
        self.is_on = {"overlap": False, "rigidBody": True}
        self.area = None
       
        # initialize the  focal length and height ranges
        self.focal_length_range = {"min": 5.0, "max": 30.0}
        self.height_range = {"min": 1.0, "max": 10.0}


        self.usd_files = {}
        if self._controller and hasattr(self._controller, 'usd_path_mapping'):
            self.update_usd_files_from_controller()


        self.frame.set_build_fn(self._build_ui_fn)


        # initialize the filter
        self.filter_text = ""
        self.filtered_usd_files = {}
        self.update_filtered_files()


    def _build_ui_fn(self):
        if self._controller and hasattr(self._controller, 'usd_path_mapping'):
            self.update_usd_files_from_controller()
            self.update_filtered_files()
           
        with self.frame:
            with ui.ScrollingFrame():  
                with ui.VStack():
                    height = 20
                    ui.Spacer(height=LINE_HEIGHT/4)  
                   
                    self._build_setarea_ui(height)
                    self._build_usd_section_ui(height)
                    self._build_random_ui(height)


                self.set_area_label(f"Isaac Sim Version: {ISAACSIM_VERSION}", 'cyan')


    def _build_setarea_ui(self, height):
        with ui.HStack(width=ui.Percent(100), height=height):
            ui.Spacer(width=20)
            self.cameras_params = ui.CollapsableFrame(
                "Set Area", collapsed=False,
                width=ui.Percent(90),
                height=COLLAPSABLE_FRAME_HEIGHT,
                style=CollapsableFrameStyle
                )
            with self.cameras_params:
                with ui.VStack():
                    self.inputs = []  # 存放數值微調器
                    with ui.HStack(width=ui.Percent(100), height=height, align_items=ui.Alignment.CENTER):
                        ui.Spacer(width=25)
                        ui.Label(f"Points", width=ui.Percent(15))
                        ui.Label(f"x_input", width=ui.Percent(35), alignment=ui.Alignment.CENTER)
                        ui.Spacer(width=25)
                        ui.Label(f"y_input", width=ui.Percent(35), alignment=ui.Alignment.CENTER)
                    ui.Spacer(height=LINE_HEIGHT/4)
                    for i in range(4):
                        with ui.HStack(width=ui.Percent(100), height=height, align_items=ui.Alignment.CENTER):
                            ui.Spacer(width=25)
                            ui.Label(f"Point {i+1}:", width=ui.Percent(15))
                            x_input = ui.FloatDrag(step=1,width=ui.Percent(35))
                            ui.Spacer(width=25)
                            y_input = ui.FloatDrag(step=1,width=ui.Percent(35))
                            self.inputs.append((x_input, y_input))
                        ui.Spacer(height=LINE_HEIGHT/8)
                    ui.Spacer(height=LINE_HEIGHT/4)
                   
                    with ui.HStack(width=ui.Percent(100), height=height):
                        ui.Spacer(width=25)
                        ui.Button("Submit", clicked_fn=self.submit, width=ui.Percent(40), height=DEFAULT_BTN_HEIGHT)
                        ui.Spacer(width=ui.Percent(10))
                        ui.Button("Refresh", clicked_fn=self.refresh_from_scene, width=ui.Percent(40), height=DEFAULT_BTN_HEIGHT)
       
        with ui.HStack(width=ui.Percent(100), height=height, align_items=ui.Alignment.CENTER):
            ui.Spacer(width=25)
            self.area_text = ui.Label("", height=height)
                   
    def _build_usd_section_ui(self, height):
        with ui.HStack(width=ui.Percent(100), height=height, align_items=ui.Alignment.CENTER):
            ui.Spacer(width=20)
            self.usd_selection_container = ui.CollapsableFrame(
                            "USD File Selection", collapsed=False,
                            width=ui.Percent(90),
                            height=COLLAPSABLE_FRAME_HEIGHT * 1.5,
                            style=CollapsableFrameStyle
                            )
            with self.usd_selection_container:
                with ui.VStack():
                    ui.Spacer(height=height/4)


                    # Search/Filter Section
                    with ui.HStack(width=ui.Percent(100), height=height, align_items=ui.Alignment.CENTER):
                        ui.Spacer(width=25)
                        ui.Label("Search:", width=ui.Percent(15))
                        self.filter_input = ui.StringField(width=ui.Percent(60))
                        self.filter_input.model.add_value_changed_fn(self.on_filter_changed)
                        ui.Spacer(width=ui.Percent(5))
                        ui.Button("Clear", clicked_fn=self.clear_filter, width=ui.Percent(15), height=height)
                   
                    ui.Spacer(height=LINE_HEIGHT/4)
                   
                    # 全選/全不選按鈕
                    with ui.HStack(width=ui.Percent(100), height=height, align_items=ui.Alignment.CENTER):
                        ui.Spacer(width=25)
                        ui.Button("Select All", clicked_fn=self.select_all_usd, width=ui.Percent(40), height=height)
                        ui.Spacer(width=ui.Percent(10))
                        ui.Button("Deselect All", clicked_fn=self.deselect_all_usd, width=ui.Percent(40), height=height)
                   
                    ui.Spacer(height=LINE_HEIGHT/4)


                    with ui.ScrollingFrame(height=100):
                        with ui.VStack():
                            self.usd_checkboxes = {}
                            for key, info in self.usd_files.items():
                                with ui.HStack(width=ui.Percent(100), height=height, align_items=ui.Alignment.CENTER):
                                    ui.Spacer(width=25)
                                    checkbox = ui.CheckBox(width=20)
                                    checkbox.model.set_value(info["selected"])
                                    checkbox.model.add_value_changed_fn(lambda model, key=key: self.on_usd_checkbox_changed(key, model.as_bool))
                                    self.usd_checkboxes[key] = checkbox
                                   
                                    ui.Spacer(width=10)
                                    ui.Label(info["name"], width=ui.Percent(70))
                                ui.Spacer(height=LINE_HEIGHT/8)
   
    def _build_random_ui(self, height):
        with ui.HStack(width=ui.Percent(100), height=height, align_items=ui.Alignment.CENTER):
            ui.Spacer(width=20)
            self.export_file_container = ui.CollapsableFrame(
                            "Random", collapsed=False,
                            width=ui.Percent(90),
                            height=COLLAPSABLE_FRAME_HEIGHT * 1.8,  # Increased height for new sections
                            style=CollapsableFrameStyle
                            )
            with self.export_file_container:
                with ui.VStack():
                    ui.Spacer(height=height/4)
                   
                    # Object Generation Section
                    with ui.HStack(width=ui.Percent(100), height=height):
                        ui.Spacer(width=25)
                        ui.Label("Object Generation", width=ui.Percent(90), style={"font_size": 14, "font_weight": "bold", "color": 0xFF00BFFF})
                   
                    ui.Spacer(height=LINE_HEIGHT/8)
                   
                    # Overlap and RigidBody controls
                    with ui.HStack(width=ui.Percent(100), height=height, align_items=ui.Alignment.CENTER):
                        ui.Spacer(width=25)
                        ui.Label(f"Overlap:", width=ui.Percent(15), alignment=ui.Alignment.LEFT)
                        ui.Spacer(width=ui.Percent(10))
                        self.button = {}
                        self.button["overlap"] = ui.Button("OFF", clicked_fn= lambda name="overlap": self.toggle(name), width=ui.Percent(65))
                        self.update_style("overlap")
                   
                    ui.Spacer(height=LINE_HEIGHT/8)
                   
                    with ui.HStack(width=ui.Percent(100), height=height, align_items=ui.Alignment.CENTER):
                        ui.Spacer(width=25)
                        ui.Label(f"RigidBody:", width=ui.Percent(19), alignment=ui.Alignment.LEFT)
                        ui.Spacer(width=ui.Percent(6))
                        self.button["rigidBody"] = ui.Button("ON", clicked_fn= lambda name="rigidBody": self.toggle(name), width=ui.Percent(65))
                        self.update_style("rigidBody")
                   
                    ui.Spacer(height=LINE_HEIGHT/4)
                   
                    with ui.HStack(width=ui.Percent(100), height=height, align_items=ui.Alignment.CENTER):  
                        ui.Spacer(width=25)
                        ui.Button("Generate the chosen USD(s)",clicked_fn=lambda: asyncio.ensure_future(self.handle_click_gen()),width=ui.Percent(90), height=DEFAULT_BTN_HEIGHT)
                   
                    ui.Spacer(height=LINE_HEIGHT/2)
                   
                    # Focal Length/Height Generation Section
                    with ui.HStack(width=ui.Percent(100), height=height):
                        ui.Spacer(width=25)
                        ui.Label("Focal Length/Height Generation", width=ui.Percent(90), style={"font_size": 14, "font_weight": "bold", "color": 0xFF00BFFF})
                   
                    ui.Spacer(height=LINE_HEIGHT/8)
                   
                    # Focal Length Range
                    with ui.HStack(width=ui.Percent(100), height=height, align_items=ui.Alignment.CENTER):
                        ui.Spacer(width=25)
                        ui.Label("Focal Length Range:", width=ui.Percent(25))
                        ui.Label("Min:", width=ui.Percent(8))
                        self.focal_min_input = ui.FloatField(width=ui.Percent(20))
                        self.focal_min_input.model.set_value(self.focal_length_range["min"])
                        self.focal_min_input.model.add_value_changed_fn(self.on_focal_min_changed)
                        ui.Spacer(width=ui.Percent(5))
                        ui.Label("Max:", width=ui.Percent(8))
                        self.focal_max_input = ui.FloatField(width=ui.Percent(20))
                        self.focal_max_input.model.set_value(self.focal_length_range["max"])
                        self.focal_max_input.model.add_value_changed_fn(self.on_focal_max_changed)
                   
                    ui.Spacer(height=LINE_HEIGHT/8)
                   
                    # Height Range
                    with ui.HStack(width=ui.Percent(100), height=height, align_items=ui.Alignment.CENTER):
                        ui.Spacer(width=25)
                        ui.Label("Height Range:", width=ui.Percent(25))
                        ui.Label("Min:", width=ui.Percent(8))
                        self.height_min_input = ui.FloatField(width=ui.Percent(20))
                        self.height_min_input.model.set_value(self.height_range["min"])
                        self.height_min_input.model.add_value_changed_fn(self.on_height_min_changed)
                        ui.Spacer(width=ui.Percent(5))
                        ui.Label("Max:", width=ui.Percent(8))
                        self.height_max_input = ui.FloatField(width=ui.Percent(20))
                        self.height_max_input.model.set_value(self.height_range["max"])
                        self.height_max_input.model.add_value_changed_fn(self.on_height_max_changed)
                   
                    ui.Spacer(height=LINE_HEIGHT/4)
                   
                    with ui.HStack(width=ui.Percent(100), height=height, align_items=ui.Alignment.CENTER):
                        ui.Spacer(width=25)
                        ui.Button("Random Position", clicked_fn=lambda: asyncio.ensure_future(self.handle_click_ran()), width=ui.Percent(90), height=DEFAULT_BTN_HEIGHT)
                       
    def teardown(self):
        self._controller = None


    def set_area_label(self, text, color = "white"):
        self.area_text.text = text
        self.area_text.set_style({"color": color})


    def area_of_triangle(self, x1, y1, x2, y2, x3, y3):
        return 0.5 * abs(x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))


    def total_area(self, coords):
        x1, y1, _ = coords[0]
        x2, y2, _ = coords[1]
        x3, y3, _ = coords[2]
        x4, y4, _ = coords[3]
        area_abc = self.area_of_triangle(x1, y1, x2, y2, x3, y3)
        area_acd = self.area_of_triangle(x1, y1, x3, y3, x4, y4)
        return area_abc + area_acd


    def submit(self):
        self.coordinates = [(inp[0].model.as_float, inp[1].model.as_float, 0) for inp in self.inputs]
        area = self.total_area(self.coordinates)
        print(f"Area: {area}, Coordinates: {self.coordinates}")
        if area > 10:
            asyncio.ensure_future(self._controller.on_click_generate_intersections(self.coordinates))
            self.set_area_label("Intersections imported successfully.", "green")
        else:
            self.set_area_label("The area is too small. Please provide larger coordinates.",'orange')


    def toggle(self, btn_name: str) -> None:
        self.is_on[btn_name] = not self.is_on[btn_name]
        self.button[btn_name].text = "ON" if self.is_on else "OFF"
        self.update_style(btn_name)


    def update_style(self, btn_name: str) -> None:
        if self.is_on[btn_name]:
            self.button[btn_name].style = {"background_color": 0xFF00b976}  
        else:
            self.button[btn_name].style = {"background_color": 0xFF888888}  


    def on_usd_checkbox_changed(self, key, value):
        """當 USD 文件 checkbox 狀態改變時調用"""
        self.usd_files[key]["selected"] = value
        print(f"USD {key} selected: {value}")
   
    def select_all_usd(self):
        """選擇所有 USD 文件 (filtered or all)"""
        # Select all in the current filtered view
        for key in self.filtered_usd_files.keys():
            if hasattr(self, 'usd_checkboxes') and key in self.usd_checkboxes:
                self.usd_checkboxes[key].model.set_value(True)
            self.usd_files[key]["selected"] = True
   
    def deselect_all_usd(self):
        """取消選擇所有 USD 文件 (filtered or all)"""
        # Deselect all in the current filtered view
        for key in self.filtered_usd_files.keys():
            if hasattr(self, 'usd_checkboxes') and key in self.usd_checkboxes:
                self.usd_checkboxes[key].model.set_value(False)
            self.usd_files[key]["selected"] = False
   
    def get_selected_usd_files(self):
        """獲取選中的 USD 文件鍵值"""
        return [key for key, info in self.usd_files.items() if info["selected"]]


    def update_filtered_files(self):
        """Update filtered files based on current filter text"""
        if not self.filter_text:
            self.filtered_usd_files = self.usd_files.copy()
        else:
            self.filtered_usd_files = {
                key: info for key, info in self.usd_files.items()
                if self.filter_text.lower() in info["name"].lower() or
                self.filter_text.lower() in key.lower()
            }


    def on_filter_changed(self, model):
        """Called when filter text changes"""
        self.filter_text = model.as_string
        self.update_filtered_files()
        self.rebuild_usd_list()


    def rebuild_usd_list(self):
        """Rebuild the USD file list with current filter"""
        if hasattr(self, 'usd_scrolling_container'):
            self.usd_scrolling_container.clear()
            with self.usd_scrolling_container:
                self.build_usd_checkboxes_content()


    def build_usd_checkboxes_content(self):
        """Build the content of the USD checkboxes"""
        height = 20
        with ui.VStack():
            self.usd_checkboxes = {}
           
            if not self.filtered_usd_files:
                # Show "No results" message when filter returns no results
                with ui.HStack(width=ui.Percent(100), height=height, align_items=ui.Alignment.CENTER):
                    ui.Spacer(width=25)
                    ui.Label("No files match your search", width=ui.Percent(70), style={"color": 0xFF888888})
                return
           
            for key, info in self.filtered_usd_files.items():
                with ui.HStack(width=ui.Percent(100), height=height, align_items=ui.Alignment.CENTER):
                    ui.Spacer(width=25)
                    checkbox = ui.CheckBox(width=20)
                    checkbox.model.set_value(info["selected"])
                    checkbox.model.add_value_changed_fn(lambda model, key=key: self.on_usd_checkbox_changed(key, model.as_bool))
                    self.usd_checkboxes[key] = checkbox
                   
                    ui.Spacer(width=10)
                    ui.Label(info["name"], width=ui.Percent(70))
                ui.Spacer(height=LINE_HEIGHT/8)


    def clear_filter(self):
        """Clear the filter and show all files"""
        if hasattr(self, 'filter_input'):
            self.filter_input.model.set_value("")
        self.filter_text = ""
        self.update_filtered_files()
        self.rebuild_usd_list()


    async def handle_click_gen(self):
        await self._controller.on_click_generate_usd()  
        self.submit()


    async def handle_click_ran(self):
        await self._controller.on_click_random_position()  
        self.submit()


    def update_usd_files_from_controller(self):
        """update usd_files from controller's usd_path_mapping"""
        if self._controller and hasattr(self._controller, 'usd_path_mapping'):
            self.usd_files = {}
            for key in self._controller.usd_path_mapping.keys():
                self.usd_files[key] = {
                    "name": key,  
                    "selected": True,  
                    "path_key": key.lower().replace(" ", "_")  # Convert to a suitable path key
                }
            print(f"Updated USD files from controller: {list(self.usd_files.keys())}")
           
    def on_focal_min_changed(self, model):
        self.focal_length_range["min"] = model.as_float
        # Ensure min is not greater than max
        if self.focal_length_range["min"] > self.focal_length_range["max"]:
            self.focal_length_range["max"] = self.focal_length_range["min"]
            self.focal_max_input.model.set_value(self.focal_length_range["max"])


    def on_focal_max_changed(self, model):
        self.focal_length_range["max"] = model.as_float
        # Ensure max is not less than min
        if self.focal_length_range["max"] < self.focal_length_range["min"]:
            self.focal_length_range["min"] = self.focal_length_range["max"]
            self.focal_min_input.model.set_value(self.focal_length_range["min"])


    def on_height_min_changed(self, model):
        self.height_range["min"] = model.as_float
        # Ensure min is not greater than max
        if self.height_range["min"] > self.height_range["max"]:
            self.height_range["max"] = self.height_range["min"]
            self.height_max_input.model.set_value(self.height_range["max"])


    def on_height_max_changed(self, model):
        self.height_range["max"] = model.as_float
        # Ensure max is not less than min
        if self.height_range["max"] < self.height_range["min"]:
            self.height_range["min"] = self.height_range["max"]
            self.height_min_input.model.set_value(self.height_range["min"])


    def get_focal_length_range(self):
        """Get the current focal length range"""
        return self.focal_length_range


    def get_height_range(self):
        """Get the current height range"""
        return self.height_range


    def refresh_from_scene(self):
        """Refresh coordinate values from manually dragged intersection prims in the scene"""
        if self._controller:
            asyncio.ensure_future(self._controller.on_click_refresh_intersections())

    def update_coordinate_inputs(self, new_coordinates):
        """Update the UI input fields with new coordinates"""
        for i, (x, y, z) in enumerate(new_coordinates):
            if i < len(self.inputs):
                self.inputs[i][0].model.set_value(x)  # x_input
                self.inputs[i][1].model.set_value(y)  # y_input
        
        # Update internal coordinates
        self.coordinates = new_coordinates
        
        # Calculate and display new area
        area = self.total_area(new_coordinates)
        self.set_area_label(f"Coordinates refreshed from scene. Area: {area:.2f}", "cyan")

       


