import time

class State:
    # This is the super-class State, which all other states inherit from. Anything added to, 
    # or removed from this state will also be added to or removed from heirs

    def __init__(self, model):
        self.model = model # Dependency injection, primarily used by certain states to access data manager component
        self.label = ""

        self.is_done = False # Used to signal to model that a State transistion must happen
        self.next_state = None # Used by some states to force transistion to another state, (usually transitory States) once
                               # current state is finished
        self.is_return_state = False
        self.should_return = False
        

        self.timestamp = 0          # Timestamp and interrupt delay are primarily used to 
        self.interrupt_delay = 200  # allow the user to exit states.
        self.is_ready_to_render = True
        

    # Each state has its own unique update() method. This method determines the State behavior,
    # as well as when the State is done. Is to be overwritten in heir-States.
    def update(self, input, *args, **kwargs):
        pass


    # Example render_data dict structure
    #  - Any undesired dict-value must still be present - replace with " "
    # Used by View component to render State data on screen if necessary
    def getStateRenderData(self):

        # render_data = {
        #     "mode" : "state",
        #     "state_descriptors" : {
        #         "title" : "Some title...",
        #         "subtitle" : " ", <- undesired value example
        #         },
        #     "value" : "Some value "
        # }
        # return render_data
        return None
    
    def createTimestamp(self, time_ms:int):
        self.timestamp = time.ticks_ms() + time_ms

    # Syntaxic sugar method to check if State must abort. If abort(), is_done = True.
    def abort(self, input):
        if input[1] and time.ticks_ms() > self.timestamp:
            return True
        return False
    
    def u16_to_volts(self, value: int, vref: float = 3.3) -> float:
        if value < 0: value = 0
        if value > 65535: value = 65535
        return value * vref / 65535.0

    # onEnter() and onExit allows for initialization and cleanup functionality
    # to be easily added to every State. Are to be overwritten in heir-States.
    def onEnter(self):
        pass
    
    def onExit(self):
        pass



class BootFailed(State):
    def __init__(self, model, reason):
        super().__init__(model)
        self.reason = reason
    
    
    def getStateRenderData(self):
        render_data = {
                    "mode" : "state",
                    "state_descriptors" : {
                        "title" : f"Boot failed",
                        "subtitle" : f"{self.reason}",
                        },
                    "value" : ""
                }
        return render_data


class Idle(State):
    # This state literally just waits for something else to happen. 

    def __init__(self, model):
        super().__init__(model)
        self.label = "idle"

    def update(self, input=None):
        pass


class StepperManualOverride(State):
    # Allows user to take manual control of a stepper motor

    def __init__(self, model):
        super().__init__(model)

        # Use only libraries when needed
        from ULN2003 import ULN2003
        from machine import Pin, ADC

        self.selected_stepper = self.model.data_manager.readConfig("stepper_to_override")

        self.SWITCH_PIN = Pin(4, Pin.OUT, value=0)

        # Setup pins for each stepper motor and ADC. Only one pin-setup is used when this State is active, 
        # depending on the selected_stepper in the config file.
        self.PINS_A = [Pin(11, Pin.OUT),
                       Pin(10, Pin.OUT),
                       Pin(9, Pin.OUT),
                       Pin(8, Pin.OUT)
                    ]
        self.PINS_B = [Pin(3, Pin.OUT),
                       Pin(2, Pin.OUT),
                       Pin(1, Pin.OUT),
                       Pin(0, Pin.OUT)
                    ]
        self.ADC = ADC(Pin(26))
        
        self.config_key = ""
        if self.selected_stepper == 0:
            self.STEPPER = ULN2003(self.PINS_A)
            self.config_key = "last_pot_a_position"
        elif self.selected_stepper == 1:
            self.STEPPER = ULN2003(self.PINS_B)
            self.config_key = "last_pot_b_position"
        
        self.step_counter = self.model.data_manager.readConfig(self.config_key)
        self.interrupt_delay = 200
        self.stepping_mult = 20
        
    # Each encoder increment steps 20 times, as one full rotation on the stepper is 4096 steps
    def update(self, input):
        self.is_ready_to_render = False
        print(f"{self} update()")
        print(f"Stepper {"a" if self.selected_stepper == 0 else "b"} counter: {self.STEPPER.step_counter}")
        if input[0] != 0:
            steps = input[0] * self.stepping_mult
            self.updateStepCounter(steps)
            
            self.STEPPER.rotate(steps=steps,direction=input[0])
            self.is_ready_to_render = True
        self.STEPPER.stop()
        if self.abort(input):
            self.is_done = True
    
    def updateStepCounter(self, steps):
        self.step_counter += steps # needs to be updated to fetch STEPPER step count
        if self.step_counter < 0:
            self.step_counter = 0
        elif self.step_counter > 3408:
            self.step_counter = 3408
    
    def getStateRenderData(self):
        render_data = {
            "mode" : "state",
            "state_descriptors" : {
                "title" : f"Adjust stepper {"a" if  self.selected_stepper == 0 else "b"}",
                "subtitle" : "ADC reading: ",
                },
            "value" : str(round(self.u16_to_volts(self.ADC.read_u16()), 4))+"V"
        }
        return render_data

    def onEnter(self):
        self.createTimestamp(self.interrupt_delay)
    
    # Update relevant stepper count in config upon State exit
    def onExit(self):
        self.model.data_manager.updateConfig(self.config_key, self.step_counter)
        

class SelectStepper(State):
    # Simply lets user select which stepper to control manually, choice is saved to config

    def __init__(self, model):
        super().__init__(model)
        self.stepper = self.model.data_manager.readConfig("stepper_to_override")
    

    def update(self, input):
        
        val = input[0]
        if val != 0:
            self.stepper = (self.stepper + val) % 2
        if self.abort(input):
            self.is_done = True
    
    def getStateRenderData(self):
        render_data = {
            "mode" : "state",
            "state_descriptors" : {
                "title" : "Select stepper",
                "subtitle" : "Stepper: ",
                },
            "value" : "a" if self.stepper == 0 else "b"
        }
        return render_data
    
    def onEnter(self):
        self.createTimestamp(self.interrupt_delay)
    
    def onExit(self):
        self.model.data_manager.updateConfig("stepper_to_override", self.stepper)


class CalToMeasure(State):
    # Transitory state between calibration and measurement States.
    # Allows the user to abort measurement after calibration when run in sequence.
    def __init__(self, model):
        super().__init__(model)
        self.y_n = True
    
    def update(self, input):

        if input[0] != 0:
            self.y_n = True if input[0] == 1 else False

        if self.abort(input):
            if self.y_n:
                self.next_state = "start_measurement"
            self.is_done = True

        
        

    def getStateRenderData(self):
        render_data = {
            "mode" : "state",
            "state_descriptors" : {
                "title" : "Cont. to measurment?",
                "subtitle" : "Y/N: ",
                },
            "value" : "Y" if self.y_n else "N"
        }
        return render_data
    
    
    def onEnter(self):
        self.createTimestamp(self.interrupt_delay)


class Calibrate(State):
        # TODO
        # show cal results before continuing to measure

    def __init__(self, model):
        super().__init__(model)
        from ULN2003 import ULN2003
        from machine import Pin, ADC
        
        self.SWITCH_PIN = Pin(4, Pin.OUT, value=0)

        self.PINS_A = [Pin(11, Pin.OUT),
                       Pin(10, Pin.OUT),
                       Pin(9, Pin.OUT),
                       Pin(8, Pin.OUT)
                    ]
        self.PINS_B = [Pin(3, Pin.OUT),
                       Pin(2, Pin.OUT),
                       Pin(1, Pin.OUT),
                       Pin(0, Pin.OUT)
                    ]
        
        self.ADC = ADC(Pin(26))

        self.STEPPER_A = ULN2003(self.PINS_A)
        self.STEPPER_B = ULN2003(self.PINS_B)

        self.label = "calibrate"
        if self.model.data_manager.current_session is not None:
            self.tube_id = self.model.data_manager.current_session.metadata["tube_index"]
        else: self.tube_id = "?!"

        self.title = f"Balancing tube #{self.tube_id}"
        self.subtitle = " "
        self.value = " "

        self.interrupt_delay = 200 # ms

        # Get settings and stepper positions from config file
        self.last_sesh_pos_a = self.model.data_manager.readConfig("last_pot_a_position")
        self.last_sesh_pos_b = self.model.data_manager.readConfig("last_pot_b_position")
        self.RESOLUTION = self.model.data_manager.readConfig("calibration_resolution")
        
        self.FULL_ROM_STEPS = 3409 # ROM in degrees / degrees per step - might be wrong?
        self.REFINED_ROM = int(self.FULL_ROM_STEPS/self.RESOLUTION) # Used when "zooming in"

        # Used to move steppers a *bit* too far to one side (+80 steps) to ensure actual resetting of stepper positions.
        # Stepper motors will be physically stopped by potmeters, which we can use to ensure we're at a position 0
        self.remaining_init_steps_a = self.FULL_ROM_STEPS-(self.FULL_ROM_STEPS-self.last_sesh_pos_a)+80
        self.remaining_init_steps_b = self.FULL_ROM_STEPS-(self.FULL_ROM_STEPS-self.last_sesh_pos_b)+80
        self.pos_initialized = False

        # Calibration statistics, used to keep track of each stepper position, increment and direction.
        self.step_counter_a = 0
        self.step_counter_b = 0
        self.steps_per_increment = int(self.FULL_ROM_STEPS/self.RESOLUTION)
        self.cal_increment_a = 0 
        self.cal_increment_b = 0
        self.b_dir = 1
        self.calibration_counter = 0

        # Data buffer specifics, currently not in use due to data duplication
        # self.MAX_BUFFER_LENGTH = 128
        # self.readings_buffer = []
        

        # Queued state, used by model.update()
        self.next_state = "cal_to_measure"


    def update(self, input):
        # Update stepper counters
        self.step_counter_a = self.STEPPER_A.step_counter
        self.step_counter_b = self.STEPPER_B.step_counter
        print(self.pos_initialized)

        # Reset both potmeters (step motor a/b 300+ degrees left)
        if not self.pos_initialized:
            self.b_dir = -1
            self.initPosition(input)

        else:
            # If reset, do two calibration runs, one to roughly get best stepper positions, 
            # one to more precisely get best positions.
            if self.calibration_counter < 2:
                self.subtitle = "Run "+str(self.calibration_counter+1)+" in progress"
                cal_run_done = self.calibrate()

                if cal_run_done:
                    self.shiftAndZoomIn()

                    if self.calibration_counter == 1:
                        # Make sure we only keep the "zoomed in" calibration data
                        self.model.data_manager.resetData("calibration_data")


            else:
                self.is_done = True
                # return "idle"
            

    # Used for precise position acquisition. "Zooms in" on a RESOLUTIONths (eg. 16ths) area of the full ROM,
    # and offsets stepper start positions to try and place previous best positions in the middle of the zoomed
    # in area. Then resets increment counters, sets new value for steps per increment.
    def shiftAndZoomIn(self):
    
        offset = self.REFINED_ROM/2

        metadata = self.model.data_manager.getSessionMetadata()
        
        current_best_a_pos = metadata["pos_a"]
        current_best_b_pos = metadata["pos_b"]

        offset_current_best_a_pos = current_best_a_pos-offset
        offset_current_best_b_pos = current_best_b_pos-offset
        
        if offset_current_best_a_pos < 0:
            offset_current_best_a_pos = 0
        if offset_current_best_b_pos < 0:
            offset_current_best_b_pos = 0

        self.STEPPER_A.moveTo(self.step_counter_a, offset_current_best_a_pos)
        self.STEPPER_B.moveTo(self.step_counter_b, offset_current_best_b_pos)

        self.cal_increment_a = 0
        self.cal_increment_b = 0
        
        self.steps_per_increment = int(self.REFINED_ROM/self.RESOLUTION)

        self.calibration_counter += 1
                    
    # If calibration increments for stepper a/b are less than the resolution, read the ADC
    def calibrate(self):
        if self.cal_increment_a < self.RESOLUTION:
            self.readADC()
            # print("\nb_dir", self.b_dir, "cal_inc_a", self.cal_increment_a, "cal_inc_b", self.cal_increment_b, "resolution", self.RESOLUTION)            
            
            if (self.b_dir == 1 and self.cal_increment_b < self.RESOLUTION-1) or (self.b_dir == -1 and self.cal_increment_b > 0):
                
                self.incrementStepper("b")
                return False
            
            
            else:
                self.incrementStepper("a")
                self.b_dir *= -1            # flip b direction
                return False
                
        else:
            return True

    # Move steppers to some position, update increment counter  
    def incrementStepper(self, stepper:str):
        if stepper not in ("a", "b"):
            raise ValueError("stepper must be either 'a' or 'b'")
        steps = self.steps_per_increment
        if stepper == "a":
            self.STEPPER_A.rotate(steps=steps)
            self.cal_increment_a += 1
        else:
            self.STEPPER_B.rotate(steps=steps, direction=self.b_dir)
            self.cal_increment_b += self.b_dir

    def initPosition(self, input):        
        
        # allow user to abort position initialization
        # if self.abort(input):
        #         print("ABORTED POSITION INITIALIZATION")
        #         self.remaining_init_steps_a = 0
        #         self.remaining_init_steps_b = 0

        # step toward init position
        if self.remaining_init_steps_a > 0:
            for stp in range(self.remaining_init_steps_a):
                self.STEPPER_A.step(self.b_dir)
                self.remaining_init_steps_a += self.b_dir

        if self.remaining_init_steps_b > 0:
            for stp in range(self.remaining_init_steps_b):
                self.STEPPER_B.step(self.b_dir)
                self.remaining_init_steps_b += self.b_dir
        
        if self.remaining_init_steps_a == 0 and self.remaining_init_steps_b == 0:
            self.resetStepCounter()
            self.pos_initialized = True
            self.b_dir = 1

    # Read ADC, and add calibration and stepper position data to the current session    
    def readADC(self):
        value = self.ADC.read_u16()
        record = (self.step_counter_a, self.step_counter_b, value)

        self.model.data_manager.addCalibrationdata(record)
        record = ()
 
    # Deprecated - was used to transfer data from buffer to session once buffer was full.
    # Disused to avoid possible data duplication
    def transferReadings(self):
        # batch = self.readings_buffer
        # self.model.data_manager.addCalibrationdata(batch)
        # self.readings_buffer.clear()
        # batch.clear()
        pass
    
    def resetStepCounter(self):
        # set current step position for both motors to 0
        self.step_counter_a = self.STEPPER_A.resetStepCounter()
        self.step_counter_b = self.STEPPER_B.resetStepCounter()
    
    def disengageMotors(self):
        self.STEPPER_A.stop()
        self.STEPPER_B.stop()
    
    def getStateRenderData(self):
        render_data = {
            "mode" : "state",
            "state_descriptors" : {
                "title" : self.title,
                "subtitle" : self.subtitle,
                },
            "value" : self.value
        }
        return render_data
    
    def updateStepperPositions(self):
        metadata = self.model.data_manager.viewSession().metadata
        a_pos = metadata["pos_a"]
        b_pos = metadata["pos_b"]
        self.model.data_manager.updateConfig("last_pot_a_position", a_pos)
        self.model.data_manager.updateConfig("last_pot_b_position", b_pos)
    
    

    # Create abort() timestamp, and set up session if it has not already been done.
    def onEnter(self):
        self.createTimestamp(self.interrupt_delay)
        if self.model.data_manager.current_session == None:
            self.model.data_manager.startSession()
            self.title = f"Balancing tube #{self.model.data_manager.current_session.metadata["tube_index"]}"

    # Disengage motors, update stepper positions and flush calibration data to file on exit
    def onExit(self):
        # print(self.model.data_manager.viewSession().metadata)
        self.disengageMotors()
        self.updateStepperPositions()
        self.model.data_manager.flushCalibrationdata()
        

class PrepMeasurement(State):
    # Transitory state, allows user to abort measurement if calibration has not been run beforehand
    def __init__(self, model):
        super().__init__(model)
        self.y_n = True
    
    def update(self, input):

        if input[0] != 0:
            self.y_n = True if input[0] == 1 else False
        
        if self.abort(input):
            if self.y_n:
                self.next_state = "start_measurement"
            elif not self.y_n:
                self.next_state = "calibrate"
            self.is_done = True
        
        

    def getStateRenderData(self):
        render_data = {
            "mode" : "state",
            "state_descriptors" : {
                "title" : "System calibrated?",
                "subtitle" : "Y/N: ",
                },
            "value" : "Y" if self.y_n else "N"
        }
        return render_data
    
    
    def onEnter(self):
        self.createTimestamp(self.interrupt_delay)
    

class StartMeasurment(State):
    # Measurement state. Sweeps DAC in steps and reads ADC for each step.
    def __init__(self, model):
        super().__init__(model)
        from machine import I2C, Pin, ADC
        from MCP4725 import MCP4725

        self.SWITCH_PIN = Pin(4, Pin.OUT, value=1)
        
        self.SDA_PIN = Pin(18)
        self.SCL_PIN = Pin(19)
        self.I2C = I2C(1, scl=self.SCL_PIN, sda=self.SDA_PIN, freq=400000)
        self.I2C_ADDRESS = 96

        self.DAC = MCP4725(i2c=self.I2C, address=self.I2C_ADDRESS)
        self.ADC = ADC(Pin(26))  # ADC0
        self.DAC_RESOLUTION = self.model.data_manager.readConfig("DAC_resolution") 
        self.dac_val = 0
        self.MEASUREMENT_RESOLUTION = 255 #self.model.data_manager.readConfig("measurement_resolution")

        self.timer = 0
        self.measurement_step = 0

        self.next_state = "display_measurement_result"
        
        self.setVoltage(0) # DAC output is ineverted. This turns the signal gain fully up
        self.init_dac_settled = False
        self.settle_timer = time.ticks_ms() + 5000 # System needs to wait ~5s for signal to settle
        self.seconds_left = 0
        self.tube_id = self.model.data_manager.current_session.metadata["tube_index"] if self.model.data_manager.current_session is not None else 0



    # Count measurement steps and check if we've passed the desired amount of steps (resolution)
    def update(self, input):

        if self.abort(input):
            self.is_done = True

        if not self.init_dac_settled:
            self.seconds_left = self.convertToSeconds()
            # Wait for signal to settle before measuring
            if time.ticks_ms() > self.settle_timer:
                    self.init_dac_settled = True

        else:
            if self.measurement_step <= self.MEASUREMENT_RESOLUTION:
                if time.ticks_ms() > self.timer:
                    # pass current measurement step to setVoltage
                    self.setVoltage(self.measurement_step)

                    self.updateTimer()

                    self.measureAndAddToSession()
                    self.measurement_step += 1
                
            else:
                
                self.is_done = True

    def convertToSeconds(self):
        return int((self.settle_timer - time.ticks_ms())/1000)


    def updateTimer(self):
        self.timer = time.ticks_ms() + 200

    # use current measurement step to determine DAC output valueby mapping measurement resolution to DAC resolution
    def setVoltage(self, val: int):
        val = int(val*(self.DAC_RESOLUTION/self.MEASUREMENT_RESOLUTION))
        if val < 0:
            self.dac_val = 0
        elif val > self.DAC_RESOLUTION:
            self.dac_val = self.DAC_RESOLUTION
        else:
            self.dac_val = val
        
        self.DAC.write(self.dac_val)

    def measureAndAddToSession(self):
        adc_val = self.ADC.read_u16()
        dac_val = self.dac_val
        self.model.data_manager.addMeasurementToSession(dac_val, adc_val)

    def getStateRenderData(self):
        if self.init_dac_settled:
            render_data = {
                "mode" : "state",
                "state_descriptors" : {
                    "title" : f"Measuring tube #{self.tube_id}",
                    "subtitle" : "Progress: ", 
                    },
                "value" : str(self.measurement_step)+"/"+str(self.MEASUREMENT_RESOLUTION)
            }
        else:
            render_data = {
                "mode" : "state",
                "state_descriptors" : {
                    "title" : "Signal is settling",
                    "subtitle" : "Please wait ", 
                    },
                "value" : f"{self.seconds_left} s"
            }
        return render_data
        
    def onEnter(self):
        self.createTimestamp(self.interrupt_delay)
        if self.model.data_manager.current_session == None:
            self.model.data_manager.startSession()
            self.tube_id = self.model.data_manager.current_session.metadata["tube_index"]
    
    def onExit(self):
        self.DAC.write(0)
        self.model.data_manager.flushMeasurementData()


class DisplayMeasurementResult(State):
    def __init__(self, model):
        super().__init__(model)
        self.pot_a_pct = self.model.data_manager.current_session.metadata["pos_a_pct"]
        self.pot_b_pct = self.model.data_manager.current_session.metadata["pos_b_pct"]
        self.id = self.model.data_manager.current_session.metadata["tube_index"]
        self.id = self.model.data_manager.current_session.metadata["tube_index"]
        self.best_balance = self.model.data_manager.current_session.metadata["lowest_pot_bal_val_dB"]
        self.next_state = "save_measurement"
        # self.page_counter = 0

    def update(self, input):
        # self.page_counter += input[0]
        # if self.page_counter < 0:
        #     self.page_counter = 0
        # elif self.page_counter > 2:
        #     self.page_counter = 2
        
        if self.abort(input):
            self.is_done = True

    def getStateRenderData(self):
        # if self.page_counter == 0:
        #     render_data = {
        #         "mode" : "state",
        #         "state_descriptors" : {
        #             "title" : f"Tube #{self.id}",
        #             "subtitle" : f"Run complete",
        #             },
        #         "value" : ""
        #     }
        # elif self.page_counter == 1:
        #     render_data = {
        #         "mode" : "state",
        #         "state_descriptors" : {
        #             "title" : f"Pot. positions:",
        #             "subtitle" : f"a: {self.pot_a_pct}% | b: {self.pot_b_pct}%",
        #             },
        #         "value" : ""
        #     }
        # elif self.page_counter == 2:
        #     render_data = {
        #     "mode" : "state",
        #     "state_descriptors" : {
        #         "title" : f"Best balance:",
        #         "subtitle" : f"{self.best_balance} dB",
        #         },
        #     "value" : ""
        # }
        render_data = {
            "mode" : "state",
            "state_descriptors" : {
                "title" : f"Results:",
                "subtitle" : f"a: {self.pot_a_pct}% b: {self.pot_b_pct}%, {self.best_balance}dB",
                },
            "value" : ""
        }
        return render_data


class SaveMeasurement(State):
    # TODO
    # Handle last minute tube id changes before saving
    # Let user know shit was saved
    def __init__(self, model):
        super().__init__(model)
        self.y_n = True
        self.id = self.model.data_manager.current_session.metadata["tube_index"]
        self.is_return_state = False

    def update(self, input):
        if input[0] != 0:
            self.y_n = True if input[0] == 1 else False
        
        if self.abort(input):
            self.is_done = True


    def save(self):
        self.model.data_manager.closeSession()
        self.model.data_manager.saveSessionToFile()

    def getStateRenderData(self):
        render_data = {
            "mode" : "state",
            "state_descriptors" : {
                "title" : f"Save tube#{self.id} data?",
                "subtitle" : "Y/N: ",
                },
            "value" : "Y" if self.y_n else "N"
        }
        return render_data
    
    def onExit(self):
        if self.y_n:
            self.save()


class ConfirmTubeID(State):
    # Allows user to cancel setting tube ID

    def __init__(self, model):
        super().__init__(model)
        self.id = self.model.data_manager.current_session.metadata["temp_tube_index"]
        self.y_n = True
        self.abort_counter = 0

    def update(self, input):
        val = input[0]
        if val != 0:
            self.y_n = True if val == 1 else False
        if self.abort(input):
            if self.y_n:
                self.abort_counter += 1
                if self.abort_counter == 2:
                    self.is_done = True
            else:
                self.is_done = True
    

    def getStateRenderData(self):
        if self.abort_counter == 0:
            render_data = {
                "mode" : "state",
                "state_descriptors" : {
                    "title" : f"Confirm tube id#{self.id}?",
                    "subtitle" : "Y/N: ",
                    },
                "value" : "Y" if self.y_n == True else "N"
            }
        else:
            render_data = {
                "mode" : "state",
                "state_descriptors" : {
                    "title" : f"id#{self.id} confirmed",
                    "subtitle" : "Press to continue",
                    },
                "value" : ""
            }
        return render_data
    
    def onEnter(self):
        self.createTimestamp(self.interrupt_delay)
    
    def onExit(self):
        session = self.model.data_manager.viewSession()
        index = session.metadata["temp_tube_index"]
        if self.y_n:
            self.model.data_manager.updateConfig("last_tube_index", index)
            self.model.data_manager.updateSessionMetadata("tube_index", index)
            self.model.data_manager.updateSessionMetadata("temp_tube_index", 0)


class SetTubeID(State):
    # Take user input and use to set tube ID

    def __init__(self, model):
        super().__init__(model)
        self.model = model
        self.index = self.model.data_manager.getTubeID()
        self.interrupt_delay = 200
        self.save_tube_id = False
        
        
    def update(self, input):
        self.index += input[0]
        if self.index < 0:
            self.index = 0
        self.model.data_manager.updateSessionMetadata("temp_tube_index", self.index)
        if self.abort(input):
            self.next_state = "confirm_tube_id"
            self.is_done = True

    
    def getStateRenderData(self):
        render_data = {
            "mode" : "state",
            "state_descriptors" : {
                "title" : "Enter tube ID",
                "subtitle" : "ID: ",
                },
            "value" : self.index
        }
        return render_data

    
    def onEnter(self):
        self.createTimestamp(300)
        if self.model.data_manager.current_session == None:
            self.model.data_manager.startSession()
    

    def onExit(self):
        pass
    

class SetDAC(State):
    # This was primarily built as a test State, and allows user to set the DAC value.
    def __init__(self,model):
        super().__init__(model)
        from machine import I2C, Pin, ADC
        from MCP4725 import MCP4725

        self.label = "set_dac"
        self.SDA_PIN = Pin(18)
        self.SCL_PIN = Pin(19)
        self.I2C = I2C(1, scl=self.SCL_PIN, sda=self.SDA_PIN, freq=400000)
        self.I2C_ADDRESS = 96
        self.DAC = MCP4725(i2c=self.I2C, address=self.I2C_ADDRESS)
        self.ADC = ADC(26)  # ADC0
        self.dac_val = float()


    def update(self, input):
        val = input[0]
        self.setVoltage(val)
        
        if self.abort(input):
            self.is_done = True

    def getStateRenderData(self):
        render_data = {
            "mode" : "state",
            "state_descriptors" : {
                "title" : "Enter DAC value",
                "subtitle" : "Value: ",
                },
            "value" : self.convert12BitToVolt()
        }
        return render_data
    
    def convert12BitToVolt(self):
        volt = 5/4096*int(self.dac_val)
        return round(volt, 3)

    def setVoltage(self, val):
        val_change = val*100
        self.dac_val += val_change
        if self.dac_val < 0:
            self.dac_val = 0
        elif self.dac_val > 4096:
            self.dac_val = 4096
        self.DAC.write(int(self.dac_val))
    
    def onEnter(self):
        self.createTimestamp(self.interrupt_delay)
    