import time


with open("bootlog.txt", "w") as f:
    f.write(f"Starting main.py\n")

import gc

MENU_CONFIG = {
                "label" : "MAIN MENU",
                "children" : [
                        {
                            "label" : "Calibration",
                            "children" : [
                                {
                                    "label" : "Balance tube",
                                    "callback" : "calibrate"
                                },
                                {
                                    "label" : "Select Stepper",
                                    "callback" : "select_stepper"
                                },
                                {
                                    "label" : "Manual Override",
                                    "callback" : "stepper_manual_override"
                                }
                                    ]
                        },
                        {
                            "label" : "Measurement",
                            "children" :[
                                {
                                    "label" : "Start Measurement",
                                    "callback" : "prep_measurement"
                                },
                                {
                                    "label" : "Set Tube ID",
                                    "callback" : "set_tube_id"
                                }
                            ]
                        }
                    ]
                }

with open("bootlog.txt", "a") as f:
    f.write(f"Loaded Menu Config\n")

class Model:
    
    # Model serves as a "conductor", tying the whole system together, and broadly telling
    # each abstraction component (Controller, MenuManager, View etc.) what to do and when.
    # As such, it *does not* need know specifics of any single component. It only asks
    # for certain new data (input data, render data), and then passes it on to whichever 
    # component need it, telling each component to update itself using the relevant data.
    def __init__(self):
        time.sleep(1)
        with open("bootlog.txt", "a") as f:
            f.write(f"Initializing Model\n")
        # import sys
        with open("bootlog.txt", "a") as f:
            f.write(f"    -   Importing modules\n")
        try:
            with open("bootlog.txt", "a") as f:
                f.write(f"      -   Importing States\n")
            import States
            with open("bootlog.txt", "a") as f:
                f.write(f"      -   Importing encoder\n")
            import encoder
            with open("bootlog.txt", "a") as f:
                f.write(f"      -   Importing MenuManager\n")
            from PCCMenuSystem import MenuManager
            with open("bootlog.txt", "a") as f:
                f.write(f"      -   Importing DataManager\n")
            from PCC189DataManager import DataManager
            with open("bootlog.txt", "a") as f:
                f.write(f"      -   Importing View\n")
            from View import View
            with open("bootlog.txt", "a") as f:
                f.write(f"      -   Imported all model modules\n")
        except Exception as e:
            with open("bootlog.txt", "a") as f:
                f.write(f"    -   Import Exception {e}\n")
            self.panic("IMPORT: " + str(e))

        with open("bootlog.txt", "a") as f:
            f.write(f"    -   Initializing MenuManager\n")
        
        self.menu = MenuManager(MENU_CONFIG)
        with open("bootlog.txt", "a") as f:
            f.write("    -   Initialized MenuManager\n")
        
        with open("bootlog.txt", "a") as f:
            f.write("    -   Initializing View\n")
        self.view = View()
        with open("bootlog.txt", "a") as f:
            f.write("    -   Initialized View\n")
        
        self.controller = encoder.RotaryEncoder(20, 21, 22)
        with open("bootlog.txt", "a") as f:
            f.write("    -   Initialized Controller\n")
        self.data_manager = None

        with open("bootlog.txt", "a") as f:
            f.write("    -   Initializing DataManager\n")
        try:
            self.data_manager = DataManager()
            with open("bootlog.txt", "a") as f:
                f.write("   -   Initialized DataManager\n")
            self.current_state = States.Idle(self)
        except Exception as e:
            with open("bootlog.txt", "a") as f:
                f.write(f"    -   BOOTFAILED: {e}\n")
            self.current_state = States.BootFailed(self, e)
        
        self.previous_state = None

        with open("bootlog.txt", "a") as f:
            f.write("    -   Listing States\n")

        self.states = {
            "idle" : States.Idle,
            "calibrate" : States.Calibrate,
            "cal_to_measure" : States.CalToMeasure,
            "set_dac": States.SetDAC,
            "set_tube_id" : States.SetTubeID,
            "confirm_tube_id" : States.ConfirmTubeID,
            "select_stepper" : States.SelectStepper,
            "stepper_manual_override" : States.StepperManualOverride,
            "prep_measurement" : States.PrepMeasurement,
            "start_measurement" : States.StartMeasurment,
            "display_measurement_result" : States.DisplayMeasurementResult,
            "save_measurement" : States.SaveMeasurement
        }

        self.time_now = 0
        self.last_time = 0
        self.timer = 0
    
    def panic(self, msg):
        raise Exception(msg)
    
    def update(self):
        # self.time_now = time.ticks_ms()
        # self.timer = self.time_now - self.last_time
        # print(f"Model update time: {self.timer}ms")
        # print("Current state: ",self.current_state.label," | ", self.current_state)

        # Have Controller Component gather. Menu then translates user input into 
        # some action (ONLY when in idle state)
        input = self.controller.gather_input() # gather_input returns an input package (int, bool) where int=-1/0/1
        print(input)
        action = None

        if self.current_state.label == "idle":
            action = self.menu.update(input) 
        
        # If action is present, either navigate back in menu, or transition into
        # relevant State
        if action is not None:
            if action == "back":
                self.menu.back()
            else:
                self.switchTo(self.states[action])
        
        # Reset to idle State once current State is done doing its thing
        if self.current_state.is_done:

            # Keep track of previous state. If next state is meant to return to current state,
            # store the current state object as previous state. Otherwise, store just the states key for current state.
            # Currently no states make use of this feature. This intended to allow for automated "marathon" measuring sessions 
            # and last minute tube ID changes before saving measurement data
            if self.current_state.is_return_state:
                self.previous_state = self.current_state
            
            # Check if the current state has another state queued. If so, schange state to queued state
            if self.current_state.next_state: 
                self.switchTo(self.states[self.current_state.next_state])
            # If no state is queued, check if current state should return to a previous state
            elif self.current_state.should_return:
                self.returnTo(self.previous_state)
            # If neither is the case, return to Idle state
            else:
                self.switchTo(self.states["idle"])
        
        # Let current state do its thing
        self.current_state.update(input)

        # Have View component display either State render data or MenuItem
        # render data, depending on whichever one is more relevant
        state_render_data = self.current_state.getStateRenderData()
        if state_render_data != None:
            if self.current_state.is_ready_to_render:
                self.view.update(state_render_data)
        else:
            menu_render_data = self.menu.getMenuRenderData()
            self.view.update(menu_render_data)
        gc.collect()
        self.last_time = self.time_now

    
    def switchTo(self, state):
        self.current_state.onExit()
        self.current_state = state(self)
        self.current_state.onEnter()
        self.view.reset()
    
    def returnTo(self, state):
        self.current_state.onExit()
        self.current_state = state
        self.view.reset()

    def getStateKey(self, state):
        return next(key for key, value in self.states.items() if value == type(state))
    

with open("bootlog.txt", "a") as f:
    f.write(f"Collecting garbage and instatiating model\n")
gc.collect()
with open("bootlog.txt", "a") as f:
    f.write(f"    -    Collected garbage\n")

model = Model()

with open("bootlog.txt", "a") as f:
    f.write("Instatiated Model\n")


with open("bootlog.txt", "a") as f:
    f.write("Entering main loop\n")
while True:
   model.update()
   
