class View():
    def __init__(self) -> None:
        import time
        from machine import I2C, Pin
        from pico_i2c_lcd import I2cLcd
        
        with open("bootlog.txt", "a") as f:
                f.write(f"      -   Setting up View Pins\n")
        
        
        # I2C setup
        self.SDA_PIN = Pin(18)
        self.SCL_PIN = Pin(19)
        with open("bootlog.txt", "a") as f:
                f.write(f"      -   Setting up View I2C\n")
        self.I2C = I2C(1, scl=self.SCL_PIN, sda=self.SDA_PIN, freq=400000)
        with open("bootlog.txt", "a") as f:
                f.write(f"        -   Done\n")
        time.sleep(2)
        # LCD setup
        self.ADDRESS = 39
        self.LCD_HEIGTH = 4
        self.LCD_WIDTH = 20
        with open("bootlog.txt", "a") as f:
                f.write(f"      -   Initializing I2cLcd\n")
        try:
            self.LCD = I2cLcd(self.I2C, self.ADDRESS, self.LCD_HEIGTH, self.LCD_WIDTH)
        except Exception as e:
            with open("bootlog.txt", "a") as f:
                f.write(f"LCD INIT FAILED: {e}\n")
            raise
        with open("bootlog.txt", "a") as f:
                f.write(f"        -   Done\n")


        # View component specific attributes
        self.prev_menu_render_data = None
        self.prev_state_descriptors = None
        self.prev_highlight_index = 0
        self.prev_value = int

    def update(self, render_data: dict):
        if render_data["mode"] == "menu":
            self.renderMenuData(render_data)

        elif render_data["mode"] == "state":
            self.renderStateData(render_data)
    
    def reset(self):
        self.LCD.clear()
        self.prev_menu_render_data = None
        self.prev_state_descriptors = None
        self.prev_highlight_index = 0
        self.prev_value = None

    def renderMenuData(self, render_data:dict):
        # Unpack render_data package
        menu_render_data = render_data["menu_items"]
        highlight_index = render_data["highlight_index"]
        
        # Only redraw menu if render_data has changed
        if menu_render_data != self.prev_menu_render_data:
            self.LCD.clear()
            for index in menu_render_data:
                self.LCD.move_to(0, index)
                self.LCD.putstr(str(menu_render_data[index]))

        # Only update highlight indicator if position has changed
        if highlight_index != self.prev_highlight_index:
            self.LCD.move_to(19, self.prev_highlight_index)
            self.LCD.putchar(" ")
        
        self.LCD.move_to(19, highlight_index)
        self.LCD.putchar("*")

        # Update previous highlight index and render_data
        self.prev_highlight_index = highlight_index
        self.prev_menu_render_data = menu_render_data

    def renderStateData(self, render_data: dict):
        # Unpack render_data package
        state_desc = render_data["state_descriptors"]
        title = state_desc["title"]
        subtitle = state_desc["subtitle"]
        value = render_data["value"]

        # Only redraw title & subtitle if state_descriptors have changed, indicating state change
        if state_desc != self.prev_state_descriptors:
            self.LCD.clear()
            self.LCD.move_to(0, 0)
            self.LCD.putstr(title)
            self.LCD.move_to(0, 1)
            self.LCD.putstr(subtitle)
            self.prev_state_descriptors = state_desc

        # Only update value if changed
        if value != self.prev_value:
            self.LCD.move_to(len(subtitle), 1)
            self.LCD.putstr(str(value) + "  ")  # overwrite old digits
        self.prev_value = value