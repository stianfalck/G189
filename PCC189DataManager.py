class DataManager:
    # DataManager will hold a MeasurementSession object containing measurement data and metadata.
    # The data contained in this object can then be saved to a file on an SD card by Datamanager
    def __init__(self) -> None:
        with open("bootlog.txt", "a") as f:
            f.write(f"      -   Importing modules\n")
            
        import machine
        import sdcard
        import uos
        import time

        with open("bootlog.txt", "a") as f:
            f.write(f"        -   Done\n")

        self.uos = uos

        with open("bootlog.txt", "a") as f:
            f.write(f"      -   Setting up DataManager SPI Pins\n")

        # Pin setup
        self.CS_PIN = machine.Pin(13, machine.Pin.OUT)
        self.SCK_PIN = machine.Pin(14, machine.Pin.OUT)
        self.MOSI_PIN = machine.Pin(15, machine.Pin.OUT) #Pico SPI TX Pin
        self.MISO_PIN = machine.Pin(12, machine.Pin.IN) #Pico SPI RX Pin

        with open("bootlog.txt", "a") as f:
            f.write(f"        -   Done\n")
        
        with open("bootlog.txt", "a") as f:
            f.write(f"      -   Setting up DataManager SPI\n")
        # SPI init
        try:
            self.SPI = machine.SPI(1, # SPI ID
                                baudrate=1000000,
                                polarity=0,
                                phase=0,
                                bits=8,
                                firstbit=machine.SPI.MSB, # Most Significant Bit
                                sck=self.SCK_PIN,
                                mosi=self.MOSI_PIN,
                                miso=self.MISO_PIN)
        except Exception as e:
            with open("bootlog.txt", "a") as f:
                f.write(f"        -    Something got fucked: {e}")
        with open("bootlog.txt", "a") as f:
            f.write(f"        -   Done\n")

        time.sleep(2)

        with open("bootlog.txt", "a") as f:
            f.write(f"      -   Mounting SD\n")
        # Mount SD
        self.SD = sdcard.SDCard(self.SPI, self.CS_PIN)
        self.VFS = uos.VfsFat(self.SD)
        with open("bootlog.txt", "a") as f:
            f.write(f"        -   Done\n")
        
        try:
            uos.mount(self.VFS, "/sd")
        except OSError:
            raise OSError("failed mounting SD")
        
        try:
            uos.mkdir("/sd/PCC 189")
            uos.mkdir("/sd/PCC 189/measurement_runs")
        except OSError:
            pass

        self.CONFIG_FILE = "/sd/PCC 189/config.txt"

        if not self.fileExists(self.CONFIG_FILE):
            print("Config not found, creating one....")
            self.createConfig()
        
            
        self.current_session = None
        self.saved_session = None

        
    
    def startSession(self):
        tube_id = self.readConfig("last_tube_index")
        in_pos = self.readConfig("last_pot_a_position")
        out_pos = self.readConfig("last_pot_b_position")
        self.current_session = MeasurementSession(tube_id, in_pos, out_pos)
    

    def getTubeID(self):
        if self.current_session != None:
            return self.current_session.metadata["tube_index"]
        else:
            return self.readConfig("last_tube_index")


    def updateSessionMetadata(self, key, val):
        if self.current_session is None:
            raise RuntimeError("No active measurement session. Call startSession() first.")
        
        self.current_session.updateMetadata(key, val)
    

    def getSessionMetadata(self):
        if self.current_session is None:
            raise RuntimeError("No active measurement session. Call startSession() first.")
        return self.current_session.metadata


    def addMeasurementToSession(self, dac_val, adc_val):
        if self.current_session is None:
            raise RuntimeError("No active measurement session. Call startSession() first.")
        self.current_session.addMeasurementData(dac_val, adc_val)

# Flush measurement data stored in session to temp file on SD
    def flushMeasurementData(self):
        if self.current_session != None:
            data = self.current_session.getMeasurementData()
            with open(self.current_session.temp_mes_data_file, "w") as file:
                file.write("IN, OUT\n")
                for entry in data:
                    file.write(f"{entry[0]}, {entry[1]}\n")
                self.resetData("measurement_data")


    def addCalibrationdata(self, data: list):
        if self.current_session is None:
            raise RuntimeError("No active measurement session. Call startSession() first.")
        
        lowest_adc = self.current_session.metadata["Lowest_potmeter_balance_value"]

        pos_a = data[0]
        pos_b = data[1]
        pos_a_pct = self.toPct(pos_a)
        pos_b_pct = self.toPct(pos_b)

        self.current_session.calibration_data.append(data)

        # If first measurement, OR if new value is lower, update metadata
        if lowest_adc is None or data[2] < lowest_adc:
            new_lowest = data[2]
            adc_dB = self.todB(new_lowest)

            self.current_session.metadata.update({
                "pos_a": pos_a,
                "pos_b": pos_b,
                "pos_a_pct": pos_a_pct,
                "pos_b_pct": pos_b_pct,
                "Lowest_potmeter_balance_value": new_lowest,
                "lowest_pot_bal_val_dB": adc_dB
            })

    

# Convert 16bit readings to dB relative to 65535
    def todB(self, val):
        import math
        if val <= 0 or val is None:
            return float('-inf')
        return int(20 * math.log10(val / 65535))


    def toPct(self, val):
        return int((val/3409)*100) # 3409 is FULL_ROM_STEPS in Calibrate state


# Flush calibration data stored in session to temp file on SD
    def flushCalibrationdata(self):
        if self.current_session != None:
            data = self.current_session.getCalibrationData()
            with open(self.current_session.temp_cal_data_file, "w", buffering=1024) as file:
                file.write("IN_POS, OUT_POS, ADC\n")
                for entry in data:
                    file.write(f"{entry[0]}, {entry[1]}, {entry[2]}\n")
                self.resetData("calibration_data")

    
    def resetData(self, type):
        if self.current_session != None:
            if type == "calibration_data":
                self.current_session.calibration_data.clear()
            elif type == "measurement_data":
                self.current_session.measurement_data.clear()  


    def viewSession(self):
        return self.current_session


    def closeSession(self):
        """Close current session and save to RAM"""
        if self.saved_session is None and self.current_session is not None:
            self.saved_session = self.current_session.getSessionData()
            self.current_session.metadata.clear()
            self.current_session.measurement_data.clear()                   
            self.current_session.calibration_data.clear()
            self.current_session = None


    def saveSessionToFile(self):
        if self.saved_session is None:
            raise RuntimeError("No stored measurement session. Call closeSession() first.")
        
        session = self.saved_session
        index = session["metadata"]["tube_index"]

        with open(f"/sd/PCC 189/Tube-{index}.csv", "w") as file:
            
            file.write("METADATA\n")

            for item in session["metadata_order"]:
                file.write(f"{item}: {session["metadata"][item]}\n")

            file.write("\nMEASUREMENT DATA\n")
            for row in session["measurements"]:
                file.write(row)


        self.updateConfig("last_tube_index", self.readConfig("last_tube_index")+1)

        self.saved_session = None
    

    def fileExists(self, file):
        try: 
            self.uos.stat(file)
            return True
        except OSError:
            return False

# Create a config file, pad values to be exactly 5 digits
    def createConfig(self):
        config = {
            "last_tube_index" : 0,
            "last_pot_a_position" : 0,
            "last_pot_b_position" : 0,
            "calibration_resolution" : 16,
            "measurement_resolution" : 512,
            "stepper_to_override" : 0,
            "DAC_resolution" : 4096
        }

        padding = 5
        with open(self.CONFIG_FILE, "w") as file:
            file.write("""Each value in this config file must be exactly 5 digits long as per the example below. 
'example_setting : 00001'\n\n""")
            for key, val in config.items():
                file.write(f"{key}: {val:0{padding}d}\n")
    

    def readConfig(self, key: str):
        try:
            with open(self.CONFIG_FILE, "r") as file:
                for line in file:
                    line = line.strip()  
                    if line.startswith(f"{key}:"):
                        return int(line.split(":", 1)[1].strip())
        except OSError:
            raise RuntimeError("Config file not found!")
        return 0
        

    def updateConfig(self, key, val):
        index_str = f"{val:05d}"  # always 5 digits, zero-padded

        with open(self.CONFIG_FILE, "r+b") as file:
            while True:
                pos = file.tell()              # start of this line
                line = file.readline()
                if not line:                   # EOF
                    break

                if line.startswith(f"{key}:".encode("ascii")):
                    new_line = f"{key}: {index_str}".encode("ascii")

                    if len(new_line) > len(line.strip()):
                        raise ValueError("New line is longer than old line! Adjust padding.")

                    # Pad to the same length as original line
                    padded = new_line + b' ' * (len(line) - len(new_line)-1)

                    # Go back and overwrite line
                    file.seek(pos)
                    file.write(padded)
                    file.write("\n")
                    file.seek(0)
                    return

        raise KeyError(f"Key '{key}' not found in config file.")


class MeasurementSession:
    # Measurement sessions contain data about the current session.

    def __init__(self, tube_id:int, pos_a, pos_b) -> None:
        self.metadata = {
            "temp_tube_index" : 0,
            "tube_index" : tube_id,
            "run_index" : 0,
            "pos_a" : pos_a,
            "pos_b" : pos_b,
            "pos_a_pct" : 0,
            "pos_b_pct" : 0,
            "Lowest_potmeter_balance_value" : None,
            "lowest_pot_bal_val_dB" : 0
        }

        # MicroPython fucks the order of the metadata dict items when writing to file.
        # This list is used to force the order of the items in saveSessionToFile()
        self.metadata_order = [
            "tube_index",
            "pos_a",
            "pos_b",
            "pos_a_pct",
            "pos_b_pct",
            "Lowest_potmeter_balance_value",
            "lowest_pot_bal_val_dB"
        ]

        self.measurement_data = []

        self.calibration_data = []
        self.temp_cal_data_file = "/sd/PCC 189/temp/temp_cal_data.csv"
        self.temp_mes_data_file = "/sd/PCC 189/temp/temp_mes_data.csv"
        

    def updateMetadata(self, key, val):
        self.metadata[key] = val

    
    def addMeasurementData(self, dac_val, adc_val):
        self.measurement_data.append((dac_val, adc_val))
    
    def getMetadata(self):
        return self.metadata
    
    def getMeasurementData(self):
        return self.measurement_data

    def getCalibrationData(self):
        return self.calibration_data

# Create and return a copy of the requested data
    def getSessionData(self):
        metadata_copy = {}
        for key, val in self.metadata.items():
            metadata_copy[key] = val
        
        metadata_order_copy = []
        for item in self.metadata_order:
            metadata_order_copy.append(item)

        measurements_copy = []
        with open(self.temp_mes_data_file, "r") as file:
            for row in file:
                measurements_copy.append(row) 

        return {
            "metadata": metadata_copy,
            "metadata_order" : metadata_order_copy,
            "measurements": measurements_copy
        }

    
